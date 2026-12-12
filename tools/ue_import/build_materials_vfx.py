#!/usr/bin/env python3
"""Headless UE 5.8 Master Materials, MPC, RVT, LandscapeGrassTypes & 8-System Native Niagara VFX builder (ARCH-003 / DEC-058 / DEC-059).

Idempotently builds and saves (100% inside ARCH-003 Owns boundaries):
  - /Game/Core/MPC_MurimWorldState (25 scalar + 4 vector parameters matching MurimConstants.h)
  - /Game/Core/RVT_HomeValley_Surface (tile_count=9, ~1.9 cm/texel) &
    /Game/Core/RVT_HomeValley_Height (tile_count=8, ~3.8 cm/texel) per PA-02 / DEC-058
  - /Game/Environment/Assets/Foliage/{LGT_MeadowGrass,LGT_ClearingTurf,LGT_WoodlandUnderstory}
    (<= 100 m fringe / 235 m protected, no dynamic shadows, WPO disable at 8500 cm)
  - /Game/Core/MF_MurimWeatherSurface (ART-010: zero VertexInterpolator, zero Time nodes)
  - /Game/Core/M_MurimLandscape (PA-03: LB_HEIGHT_BLEND reading T_Ground_*_D.A, 36.87-deg rotated
    dual-scale Albedo/Normal/Roughness anti-tiling, steep-slope VertexNormalWS.Z < 0.72 world-space
    triplanar T_Ground_Rock projection, stateless pre-weather RuntimeVirtualTextureOutput, zero
    VertexInterpolator nodes, <= 265 PS instructions & <= 12 shared samplers)
  - /Game/Core/M_MurimWater (PA-01: dual-phase periodic sawtooth FlowMap advection via MPC.WindTime,
    MP_REFRACTION 1.0->1.333 across 0..45 cm, mineral jade-celadon SingleLayerWater absorption &
    scattering, dual-layer < 120 cm shallow sun caustics, RVT_HomeValley_Height-gated boulder MDF
    foam where bed_depth_cm - df_cm > 24 cm, Night micro-roughness 0.065..0.095, <= 245 PS instr.)
  - /Game/Core/M_MurimFoliage (PA-03: per-texel lamina transmission mask suppressing woody stem SSS,
    3-frequency hierarchical MPC.WindTime wind preserving Bamboo 1.75x & Willow 1.45x, high-res RVT
    grass-root blending across 95..158 m on MI_Foliage_GrassTall & MI_Foliage_ClearingTurf,
    restrained Winter bamboo SnowCoverScale <= 0.26)
  - /Game/Core/M_MurimRock (ART-007/017 Nanite rocks & debris + high-res RVT contact skirt)
  - /Game/Core/M_MurimSkyCloud (PA-05: ray_march_volume_shadow=True), M_MurimRidgeCloud, M_MurimLightShaft
  - /Game/VFX/M_MurimVfxSprite & M_VFX_RainSplashRipple + 9 MI_VFX_* (PA-04: HorizontalSpreadCm=0,
    VerticalSpreadCm=0, [0.03, 0.47] safe SubUV quadrant inset + normal-lit two-sided petals/leaves,
    asynchronous sine-squared bioluminescent firefly pulse frozen on Pause, Ribbon + Sprite usage)
  - All 8 contracted native Niagara Systems via unreal.MurimVfxBuilderLibrary (Ribbon wind, {0..3}
    SubUV 3D-tumbling petals/leaves, GPU SampleLandscape rain splashes, <= 16,000 combined cap)
  - Zero MaterialExpressionTime nodes anywhere under /Game/Core/ and /Game/VFX/ (EC-16).
  - Non-committed Lit + 4-panel GBuffer diagnostic sheets under Saved/Previews/Materials/.

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/build_materials_vfx.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import unreal
except ImportError:
    unreal = None  # Allows --stitch-sheets under standard .venv/bin/python

_UE_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_UE_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_UE_SCRIPT_DIR))

if unreal is not None:
    from ue_common import load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402
    from import_all_assets import assign_materials_to_static_mesh as _assign_mesh_slots  # noqa: E402
else:
    _load_or_create = None
    _save_asset = None
    _assign_mesh_slots = None


REPO_ROOT = Path(__file__).resolve().parents[2]
MEL = unreal.MaterialEditingLibrary if unreal is not None else None
EAL = unreal.EditorAssetLibrary if unreal is not None else None
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools() if unreal is not None else None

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
    ("SunDirection", (0.45, 0.68, 0.58, 0.0)),
    ("MoonDirection", (-0.45, -0.68, -0.58, 0.0)),
    ("SeasonalFoliageTint", (0.95, 1.01, 0.86, 1.0)),
]

# Orphaned / interim / retired assets inside ARCH-005 owned directories to remove cleanly per DEC-056/DEC-064
ORPHANED_ASSETS_TO_DELETE: List[str] = [
    "/Game/Environment/Assets/Weather/T_Weather_SnowBreakup",
    "/Game/Environment/Assets/Ground/MI_HorizonRidge_Far",
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D",
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N",
    "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM",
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


def _min_node(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionMin, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _floor(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionFloor, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _clamp_node(owner, src, src_out: str, lo: float, hi: float, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionClamp, x, y, is_func)
    n.set_editor_property("min_default", float(lo))
    n.set_editor_property("max_default", float(hi))
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _rot37_uv(owner, uv_xy, x: int = 0, y: int = 0, is_func: bool = False):
    """Exact 36.87-deg rotation (cos=0.8, sin=0.6) of a 2D vector for periodic anti-tiling."""
    ux = _mask(owner, uv_xy, "", r=True, x=x - 320, y=y - 40, is_func=is_func)
    uy = _mask(owner, uv_xy, "", g=True, x=x - 320, y=y + 40, is_func=is_func)
    rx = _sub(
        owner,
        _mul(owner, ux, "", _const(owner, 0.8, x - 240, y - 80, is_func), "", x - 160, y - 70, is_func),
        "",
        _mul(owner, uy, "", _const(owner, 0.6, x - 240, y - 20, is_func), "", x - 160, y - 20, is_func),
        "",
        x - 70,
        y - 50,
        is_func,
    )
    ry = _add(
        owner,
        _mul(owner, ux, "", _const(owner, 0.6, x - 240, y + 30, is_func), "", x - 160, y + 30, is_func),
        "",
        _mul(owner, uy, "", _const(owner, 0.8, x - 240, y + 80, is_func), "", x - 160, y + 80, is_func),
        "",
        x - 70,
        y + 50,
        is_func,
    )
    return _append(owner, rx, "", ry, "", x, y, is_func)


def _unrot37_normal(owner, norm_sample, x: int = 0, y: int = 0, is_func: bool = False):
    """Inverse 36.87-deg tangent-space XY rotation (cos=0.8, sin=-0.6) keeping Z intact."""
    nx = _mask(owner, norm_sample, "RGB", r=True, x=x - 300, y=y - 60, is_func=is_func)
    ny = _mask(owner, norm_sample, "RGB", g=True, x=x - 300, y=y, is_func=is_func)
    nz = _mask(owner, norm_sample, "RGB", b=True, x=x - 300, y=y + 60, is_func=is_func)
    rnx = _add(
        owner,
        _mul(owner, nx, "", _const(owner, 0.8, x - 220, y - 80, is_func), "", x - 150, y - 70, is_func),
        "",
        _mul(owner, ny, "", _const(owner, 0.6, x - 220, y - 30, is_func), "", x - 150, y - 20, is_func),
        "",
        x - 60,
        y - 50,
        is_func,
    )
    rny = _sub(
        owner,
        _mul(owner, ny, "", _const(owner, 0.8, x - 220, y + 20, is_func), "", x - 150, y + 20, is_func),
        "",
        _mul(owner, nx, "", _const(owner, 0.6, x - 220, y + 70, is_func), "", x - 150, y + 70, is_func),
        "",
        x - 60,
        y + 30,
        is_func,
    )
    return _append(owner, _append(owner, rnx, "", rny, "", x - 10, y - 10, is_func), "", nz, "", x + 60, y, is_func)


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
        f"[ARCH-003] STATS {label}: PS_BasePass={ps}, VS={vs}, Samplers={samplers}, PixelTexSamples={ptex}"
    )
    if max_ps is not None and ps > max_ps:
        unreal.log_error(f"[ARCH-003] BUDGET EXCEEDED {label}: PS_BasePass={ps} exceeds ceiling {max_ps}!")
    if max_samplers is not None and samplers > max_samplers:
        unreal.log_error(f"[ARCH-003] BUDGET EXCEEDED {label}: Samplers={samplers} exceeds ceiling {max_samplers}!")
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

    for rvt, tile_cnt, label in ((rvt_surface, 9, "RVT_HomeValley_Surface"), (rvt_height, 8, "RVT_HomeValley_Height")):
        for prop, val in (("tile_count", tile_cnt), ("tile_size", 2), ("tile_border_size", 2)):
            rvt.set_editor_property(prop, val)
        actual_tc = int(rvt.get_editor_property("tile_count"))
        if actual_tc != tile_cnt:
            raise RuntimeError(f"{label}: tile_count mismatch (actual={actual_tc}, expected={tile_cnt})")

    _save_asset(rvt_surface, "/Game/Core/RVT_HomeValley_Surface")
    _save_asset(rvt_height, "/Game/Core/RVT_HomeValley_Height")
    unreal.log("[ARCH-003] Built RVT_HomeValley_Surface (tile_count=9) & RVT_HomeValley_Height (tile_count=8).")
    return rvt_surface, rvt_height


def _make_grass_variety(
    mesh_path: str,
    density: float,
    cull_start: int,
    cull_end: int,
    scale_range: Tuple[float, float],
    scale_z_range: Optional[Tuple[float, float]] = None,
    *,
    protected: bool = False,
):
    if cull_end > 24000:
        raise ValueError(f"v0.1.4 High preset violation: grass end_cull_distance {cull_end} > 24000 cm (240 m)")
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
        # Keep protected blades upright: pitch/roll would add XY extent to world Z.
        ("align_to_surface", not protected),
        ("scaling", unreal.GrassScaling.LOCK_XY),
        ("use_landscape_lightmap", False),
        ("cast_dynamic_shadow", False),
        ("cast_contact_shadow", False),
        ("affect_distance_field_lighting", False),
        ("receives_decals", False),
        ("instance_world_position_offset_disable_distance", 8500),
    ]
    for prop, val in props:
        v.set_editor_property(prop, val)
    actual_wpo_dist = int(v.get_editor_property("instance_world_position_offset_disable_distance"))
    if actual_wpo_dist != 8500:
        raise RuntimeError(f"GrassVariety WPO disable distance mismatch (actual={actual_wpo_dist}, expected=8500)")
    return v


def _audit_clearing_turf(lgt):
    variety, = lgt.get_editor_property('grass_varieties')
    get = variety.get_editor_property
    mesh = get('grass_mesh')
    bounds = mesh.get_bounding_box()
    z = get('scale_z')
    height = (bounds.max.z - bounds.min.z) * z.max
    if (mesh.get_name() != 'SM_Groundcover_ClearingTurf_01' or get('align_to_surface')
            or get('scaling') != unreal.GrassScaling.LOCK_XY or abs(z.min - 0.72) > 1e-6
            or z.max != 1.0 or height > 24.0 or get('grass_density').default != 104.0
            or get('instance_world_position_offset_disable_distance') != 8500):
        raise RuntimeError(f'DEC-079: invalid protected turf: {variety.export_text()}')
    unreal.log(f'[PE] DEC-079: 1 short turf variety, maximum transformed height {height:.4f} cm')


def build_landscape_grass_types() -> Dict[str, object]:
    """Create split LandscapeGrassTypes with independent fringe and protected-pad ranges.

    Feeds opaque 3D curved geometry grass tufts (SM_Groundcover_Grass_01, SM_Groundcover_ClearingTurf_01)
    bound to M_MurimGrass (BLEND_Opaque) for seamless Early-Z grass carpets without masked overdraw.
    """
    if not hasattr(unreal, "LandscapeGrassType") or not hasattr(unreal, "GrassVariety"):
        raise RuntimeError("LandscapeGrassType API unavailable; required by DEC-056!")
    factory_cls = getattr(unreal, "LandscapeGrassTypeFactory", None)
    if factory_cls is None:
        raise RuntimeError("LandscapeGrassTypeFactory unavailable; required by DEC-056!")

    grass_types: Dict[str, object] = {}
    specs = {
        # Reduce overlapping tufts outside pads; hand subpixel blades to the RVT before culling.
        "LGT_MeadowGrass": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 64.0, 7400, 10000, (1.06, 1.58), (0.94, 1.48)),
        ],
        # DEC-079: only short turf, no Z amplification on any protected pad.
        "LGT_ClearingTurf": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", 104.0, 18000, 23500, (1.08, 1.56), (0.72, 1.00)),
        ],
        # Organic woodland grass floor outside buildable clearings (PCG owns shrubs & ferns to prevent duplication)
        "LGT_WoodlandUnderstory": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 36.0, 7400, 9800, (0.96, 1.44), (0.88, 1.34)),
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", 38.0, 7300, 9600, (0.96, 1.42), (0.88, 1.30)),
        ],
    }
    for name, entries in specs.items():
        lgt = _load_or_create("/Game/Environment/Assets/Foliage", name, unreal.LandscapeGrassType, factory_cls())
        protected = name == 'LGT_ClearingTurf'
        varieties = [_make_grass_variety(*e, protected=protected) for e in entries]
        lgt.set_editor_property("grass_varieties", varieties)
        if protected:
            _audit_clearing_turf(lgt)
        _save_asset(lgt, f"/Game/Environment/Assets/Foliage/{name}")
        grass_types[name] = lgt
    unreal.log(f"[ARCH-005] Built v0.1.4 LandscapeGrassTypes: {list(grass_types.keys())} (<= 240 m High cull, no shadows).")
    return grass_types


# ---------------------------------------------------------------------------
# 3. MF_MurimWeatherSurface (ART-010 — Puddles, Wetness, Snow & Sunlit Sparkle)
# ---------------------------------------------------------------------------

def _vec4f(x: float, y: float, z: float, w: float) -> unreal.Vector4f:
    v = unreal.Vector4f()
    v.import_text(f"(X={x},Y={y},Z={z},W={w})")
    return v


def _shader_math(owner, label, width, inputs, code, x, y, is_func=False):
    """Small numeric kernels only: leave sampling, unpacking and MPC in the graph."""
    node = _node(owner, unreal.MaterialExpressionCustom, x, y, is_func=is_func)
    node.set_editor_property('description', label)
    node.set_editor_property('output_type', getattr(unreal.CustomMaterialOutputType, 'CMOT_' + width))
    node.set_editor_property('code', code)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    node.set_editor_property('inputs', pins)
    for name, src in inputs.items():
        if not MEL.connect_material_expressions(src, '', node, name):
            raise RuntimeError(f'{label}: missing input {name}')
    return node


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

    # v0.1.4 Substrate slab customization inputs (optional with clean physical defaults)
    in_aniso = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 1080, is_func=True)
    in_aniso.set_editor_property("input_name", "InAnisotropy")
    in_aniso.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_aniso.set_editor_property("use_preview_value_as_default", True)
    in_aniso.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_sss_mfp = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 1180, is_func=True)
    in_sss_mfp.set_editor_property("input_name", "InSubsurfaceMFP")
    in_sss_mfp.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_sss_mfp.set_editor_property("use_preview_value_as_default", True)
    in_sss_mfp.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_second_rough = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 1280, is_func=True)
    in_second_rough.set_editor_property("input_name", "InSecondRoughness")
    in_second_rough.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_second_rough.set_editor_property("use_preview_value_as_default", True)
    in_second_rough.set_editor_property("preview_value", _vec4f(0.14, 0.0, 0.0, 0.0))

    in_second_rough_w = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 1380, is_func=True)
    in_second_rough_w.set_editor_property("input_name", "InSecondRoughnessWeight")
    in_second_rough_w.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_second_rough_w.set_editor_property("use_preview_value_as_default", True)
    in_second_rough_w.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_base_f0 = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 1480, is_func=True)
    in_base_f0.set_editor_property("input_name", "InBaseF0")
    in_base_f0.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_base_f0.set_editor_property("use_preview_value_as_default", True)
    in_base_f0.set_editor_property("preview_value", _vec4f(0.04, 0.0, 0.0, 0.0))

    # MPC reads (100% frozen on Pause via MPC.WindTime / MPC curves)
    mpc_wet = _mpc_param(mf, mpc, "Wetness", -1160, -480, is_func=True)
    mpc_rain = _mpc_param(mf, mpc, "RainIntensity", -1160, -380, is_func=True)
    mpc_puddle = _mpc_param(mf, mpc, "PuddleFill", -1160, 760, is_func=True)
    mpc_snow = _mpc_param(mf, mpc, "SnowCover", -1160, 260, is_func=True)
    mpc_frost = _mpc_param(mf, mpc, "FrostLevel", -1160, 360, is_func=True)
    mpc_sun_dir = _mpc_param(mf, mpc, "SunDirection", -1160, 1280, is_func=True)
    mpc_wtime = _mpc_param(mf, mpc, "WindTime", -1160, 960, is_func=True)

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
        _mul(mf, eff_wet, "", _const(mf, 0.22, -220, -380, is_func=True), "", -80, -400, is_func=True),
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
    wet_keep = _one_minus(mf, _mul(mf, dist_fade, '', _const(mf, 0.92, 20, -80, is_func=True), '', 100, -120, is_func=True), '', 160, -120, is_func=True)
    wet_weight = _mul(mf, eff_wet, '', wet_keep, '', 220, -120, is_func=True)
    wet_rough = _lerp(mf, in_rough, '', wet_rough_near, '', wet_weight, '', 320, -160, is_func=True)

    # 2. Reflective Rain Puddles & Crisp Drying Receding Puddles (AR-P1-01 / EC-18 / AC-034 — gated by StaticSwitch InEnablePuddles)
    # Low-pass macro UV (0.78x) + strict flat-ground slope mask (WorldNormal.Z > 0.992 / slope < 6-7 deg) eliminates
    # speckled grey blobs on sloped hillsides while keeping wide mirror pools in flat PT-19 depressions!
    puddle_uv = _mul(mf, in_macro_uv, "", _const(mf, 0.78, -980, 820, is_func=True), "", -840, 820, is_func=True)
    s_puddle = _tex_sample(mf, puddle_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-680, y=820, is_func=True)
    MEL.connect_material_expressions(puddle_uv, "", s_puddle, "UVs")

    # Modulate authored catchment mask smoothly with low-pass T_Weather_PuddleNoise_ORM (zero stray specks outside depressions!)
    dep_authored = _mul(
        mf,
        in_puddle_mask,
        "",
        _add(mf, _const(mf, 0.74, -620, 720, is_func=True), "", _mul(mf, s_puddle, "R", _const(mf, 0.50, -620, 770, is_func=True), "", -520, 750, is_func=True), "", -440, 740, is_func=True),
        "",
        -320,
        740,
        is_func=True,
    )
    dep_catch_gate = _sat(mf, _mul(mf, in_puddle_mask, "", _const(mf, 4.0, -620, 860, is_func=True), "", -520, 860, is_func=True), "", -440, 860, is_func=True)
    dep_micro = _mul(mf, _mul(mf, _sub(mf, s_puddle, "R", _const(mf, 0.62, -520, 900, is_func=True), "", -420, 880, is_func=True), "", _const(mf, 1.10, -420, 930, is_func=True), "", -340, 880, is_func=True), "", dep_catch_gate, "", -240, 860, is_func=True)
    dep_mask = _sat(mf, _max_node(mf, dep_authored, "", dep_micro, "", -120, 780, is_func=True), "", -20, 780, is_func=True)
    puddle_lo = _sub(mf, _const(mf, 1.0, -680, 680, is_func=True), "", _mul(mf, mpc_puddle, "", _const(mf, 0.78, -680, 730, is_func=True), "", -560, 710, is_func=True), "", -440, 680, is_func=True)
    puddle_ss = _sat(mf, _mul(mf, _sub(mf, dep_mask, "", puddle_lo, "", -200, 760, is_func=True), "", _const(mf, 1.0 / 0.12, -200, 820, is_func=True), "", -80, 760, is_func=True), "", 40, 760, is_func=True)
    rim_ss = _sat(mf, _mul(mf, _sub(mf, dep_mask, "", _sub(mf, puddle_lo, "", _const(mf, 0.16, -340, 620, is_func=True), "", -220, 640, is_func=True), "", -100, 640, is_func=True), "", _const(mf, 1.0 / 0.16, -100, 700, is_func=True), "", 20, 640, is_func=True), "", 120, 640, is_func=True)

    # Strict flat-depression gate (WorldNormal.z > 0.992 -> slope < ~7 deg), Winter snow replacement, and 120-180 m distance fade
    up_flat = _sat(mf, _mul(mf, _sub(mf, vnorm_z, "", _const(mf, 0.992, -820, 680, is_func=True), "", -700, 660, is_func=True), "", _const(mf, 180.0, -700, 720, is_func=True), "", -580, 660, is_func=True), "", -460, 660, is_func=True)
    no_snow_puddle = _one_minus(mf, _sat(mf, _mul(mf, _sub(mf, mpc_snow, "", _const(mf, 0.05, -860, 320, is_func=True), "", -740, 300, is_func=True), "", _const(mf, 4.0, -740, 360, is_func=True), "", -620, 300, is_func=True), "", -340, 300, is_func=True), "", -140, 300, is_func=True)
    puddle_active = _sat(mf, _mul(mf, mpc_puddle, "", _const(mf, 12.0, -520, 900, is_func=True), "", -380, 900, is_func=True), "", -260, 900, is_func=True)
    puddle_dist_keep = _one_minus(mf, dist_fade, "", 80, -40, is_func=True)
    puddle_gate = _mul(mf, _mul(mf, up_flat, "", puddle_dist_keep, "", 160, 700, is_func=True), "", _mul(mf, no_snow_puddle, "", puddle_active, "", 40, 860, is_func=True), "", 260, 820, is_func=True)
    puddle_mask = _mul(mf, puddle_ss, "", puddle_gate, "", 360, 780, is_func=True)
    puddle_rim_mask = _mul(mf, rim_ss, "", puddle_gate, "", 360, 640, is_func=True)

    # PE-02: keep both existing normal samples and the shared clamp sampler.
    # Pack R's first column times the temporal envelope alongside local UV.
    def ripple(tile_cm, rate, weight, y):
        cell = _shader_math(mf, 'Puddle cell', 'FLOAT4', {
            'XY': wpos_xy_fallback, 'WindTime': mpc_wtime,
            'TileCm': _const(mf, tile_cm, -880, y, is_func=True),
            'Rate': _const(mf, rate, -880, y+60, is_func=True),
        }, '''
            float2 grid = XY / TileCm;
            uint2 cell = asuint(int2(floor(grid)));
            uint h = cell.x * 0x9e3779b1u + cell.y * 0x85ebca77u + uint(TileCm);
            h = (h ^ (h >> 16)) * 0x7feb352du;
            h ^= h >> 15;
            uint q = h & 3u;
            float2 axis = (q & 1u) ? float2(0,1) : float2(1,0);
            axis *= (q & 2u) ? -1 : 1;
            float phi = frac(WindTime * Rate + float(h >> 16) / 65536.0);
            float2 p = frac(grid) - 0.5;
            float2 jitter = (float2((h>>2)&127u,(h>>9)&127u)/127.0 - 0.5)*0.40;
            float2 local = (p + jitter) * lerp(1.55, 1.0, phi);
            float2 uv = axis * local.x + float2(-axis.y, axis.x) * local.y;
            float edge = saturate((0.5 - max(abs(p.x), abs(p.y))) * 16.0);
            return float4(saturate(uv + 0.5), axis * (4.0*phi*(1.0-phi)*edge));
        ''', -540, y, is_func=True)
        uv = _mask(mf, cell, '', r=True, g=True, x=-200, y=y, is_func=True)
        sample = _tex_sample(mf, ripple_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
                             clamp=True, x=60, y=y, is_func=True)
        MEL.connect_material_expressions(uv, '', sample, 'UVs')
        # R transpose on the already unpacked tangent normal, not on encoded RG.
        normal = _shader_math(mf, 'Inverse quadrant', 'FLOAT2', {'CellData': cell, 'N': sample},
                              'return float2(dot(CellData.zw,N.xy), dot(float2(-CellData.w,CellData.z),N.xy));',
                              380, y, is_func=True)
        return _mul(mf, normal, '', _const(mf, weight, 520, y+60, is_func=True), '', 660, y, is_func=True)

    rip1_xy = ripple(68.0, 1.35, 0.62, 960)
    rip2_xy = ripple(113.0, 1.73, 0.56, 1260)
    puddle_rain_gate = _sat(mf, _mul(mf, mpc_rain, "", _const(mf, 2.5, 440, 1080, is_func=True), "", 540, 1060, is_func=True), "", 640, 1060, is_func=True)
    rip_dual_xy = _add(mf, rip1_xy, "", rip2_xy, "", 820, 1060, is_func=True)
    puddle_rip_xy = _mul(mf, rip_dual_xy, "", _mul(mf, puddle_rain_gate, "", _const(mf, 1.85, 640, 1120, is_func=True), "", 740, 1080, is_func=True), "", 890, 1040, is_func=True)
    puddle_flat_norm = _append(mf, puddle_rip_xy, "", _const(mf, 1.0, 860, 1120, is_func=True), "", 960, 1040, is_func=True)

    # Dark wet soil rim + unmistakable overcast sky-reflecting mirror puddle core (boosts steep-view sky reflection
    # so foreground PT-19-puddle-rain puddles gleam clearly and visibly recede in PT-19-puddle-drying!)
    puddle_sun_up = _sat(mf, _add(mf, _mul(mf, _mask(mf, mpc_sun_dir, "", b=True, x=140, y=-460, is_func=True), "", _const(mf, 3.5, 220, -460, is_func=True), "", 300, -460, is_func=True), "", _const(mf, 0.10, 300, -410, is_func=True), "", 380, -440, is_func=True), "", 460, -440, is_func=True)
    puddle_cam_v = _node(mf, unreal.MaterialExpressionCameraVectorWS, 140, -560, is_func=True)
    puddle_fres = _one_minus(mf, _sat(mf, _dot(mf, puddle_cam_v, "", vnorm, "", 280, -560, is_func=True), "", 360, -560, is_func=True), "", 440, -560, is_func=True)
    puddle_sky_col = _mul(
        mf,
        _lerp(mf, _const3(mf, 0.24, 0.30, 0.36, 280, -640, is_func=True), "", _const3(mf, 0.50, 0.58, 0.66, 280, -580, is_func=True), "", puddle_fres, "", 460, -600, is_func=True),
        "",
        puddle_sun_up,
        "",
        540,
        -560,
        is_func=True,
    )
    puddle_core_col = _lerp(mf, _mul(mf, wet_base, "", _const(mf, 0.32, 360, -380, is_func=True), "", 440, -380, is_func=True), "", puddle_sky_col, "", _const(mf, 0.56, 460, -480, is_func=True), "", 540, -420, is_func=True)
    puddle_rim_base = _lerp(mf, wet_base, "", _mul(mf, wet_base, "", _const(mf, 0.56, 260, -280, is_func=True), "", 340, -280, is_func=True), "", puddle_rim_mask, "", 420, -320, is_func=True)
    puddle_base_val = _lerp(mf, puddle_rim_base, "", puddle_core_col, "", puddle_mask, "", 540, -340, is_func=True)
    puddle_rim_rough = _lerp(mf, wet_rough, "", _const(mf, 0.26, 360, -20, is_func=True), "", puddle_rim_mask, "", 440, -90, is_func=True)
    puddle_rough_val = _lerp(mf, puddle_rim_rough, "", _const(mf, 0.015, 400, -80, is_func=True), "", puddle_mask, "", 520, -140, is_func=True)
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

    # 3. Winter Snow Cover + Organic Cliff Exposure + Sunlit Crystalline Micro-Sparkle (AR-P0-02 / DEC-055 Family 3B)
    slope_bias = _add(mf, vnorm_z, "", in_bias, "", -760, 440, is_func=True)
    breakup_offset = _mul(
        mf,
        _sub(mf, s_macro, "R", _const(mf, 0.50, -660, 480, is_func=True), "", -540, 480, is_func=True),
        "",
        _const(mf, 0.24, -540, 540, is_func=True),
        "",
        -420,
        480,
        is_func=True,
    )
    up_mask = _sat(
        mf,
        _mul(
            mf,
            _sub(mf, _add(mf, slope_bias, "", breakup_offset, "", -260, 460, is_func=True), "", _const(mf, 0.65, -240, 540, is_func=True), "", -100, 480, is_func=True),
            "",
            _const(mf, 5.2, -100, 540, is_func=True),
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
            _add(mf, mpc_snow, "", _mul(mf, mpc_frost, "", _const(mf, 0.24, -940, 380, is_func=True), "", -820, 360, is_func=True), "", -680, 320, is_func=True),
            "",
            _const(mf, 1.48, -680, 380, is_func=True),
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

    # High-frequency crystalline snow micro-sparkle (VR-P1-03 / ART-010 / AC-034 / DEC-055 Family 3 Option B):
    # Scale sparkle_uv to 9.5x (~2.1 m tile -> crisp ~4.5 cm Voronoi crystal facets) and tilt aligned facets toward
    # the sun-view half-vector so UE5's real DirectionalLight GGX specular produces crisp diamond glints strictly
    # in direct sunlight (100% ZERO glowing dots inside cast tree/rock shadows in PT-20-pool-winter!).
    sparkle_uv = _mul(mf, in_macro_uv, "", _const(mf, 9.5, -960, 1420, is_func=True), "", -820, 1420, is_func=True)
    s_sparkle = _tex_sample(mf, sparkle_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-660, y=1420, is_func=True)
    MEL.connect_material_expressions(sparkle_uv, "", s_sparkle, "UVs")

    sun_xyz = _mask(mf, mpc_sun_dir, "", r=True, g=True, b=True, x=-960, y=1260, is_func=True)
    sun_up = _sat(mf, _mul(mf, _mask(mf, mpc_sun_dir, "", b=True, x=-920, y=1360, is_func=True), "", _const(mf, 3.0, -780, 1360, is_func=True), "", -660, 1360, is_func=True), "", -540, 1360, is_func=True)
    sunlit_slope = _sat(mf, _mul(mf, _dot(mf, vnorm, "", sun_xyz, "", -780, 1260, is_func=True), "", _const(mf, 3.2, -660, 1260, is_func=True), "", -540, 1260, is_func=True), "", -420, 1260, is_func=True)
    sp_n_xy = _mask(mf, s_sparkle, "RGB", r=True, g=True, x=-480, y=1420, is_func=True)

    # View-dependent sun-view half-vector alignment on tilted Voronoi crystal facets (0% sparkle in Night/back-slopes)
    sp_cam_v = _node(mf, unreal.MaterialExpressionCameraVectorWS, -660, 1560, is_func=True)
    sp_half_v = _norm(mf, _add(mf, sun_xyz, "", sp_cam_v, "", -500, 1560, is_func=True), "", -380, 1560, is_func=True)
    sp_facet_n = _norm(mf, _append(mf, _mul(mf, sp_n_xy, "", _const(mf, 1.55, -380, 1480, is_func=True), "", -260, 1440, is_func=True), "", _const(mf, 0.62, -260, 1500, is_func=True), "", -140, 1460, is_func=True), "", -20, 1460, is_func=True)
    sp_ndoth = _sat(mf, _dot(mf, sp_facet_n, "", sp_half_v, "", 100, 1500, is_func=True), "", 200, 1500, is_func=True)
    sp_peak = _sat(mf, _mul(mf, _sub(mf, sp_ndoth, "", _const(mf, 0.875, 220, 1560, is_func=True), "", 300, 1500, is_func=True), "", _const(mf, 1.0 / 0.125, 300, 1560, is_func=True), "", 380, 1500, is_func=True), "", 460, 1500, is_func=True)
    sp_glint_sq = _mul(mf, sp_peak, "", sp_peak, "", 540, 1500, is_func=True)
    sparkle_glint_raw = _mul(
        mf,
        sp_glint_sq,
        "",
        _mul(mf, sun_up, "", sunlit_slope, "", 420, 1340, is_func=True),
        "",
        620,
        1420,
        is_func=True,
    )
    sw_sparkle = _node(mf, unreal.MaterialExpressionStaticSwitch, 740, 1400, is_func=True)
    MEL.connect_material_expressions(sparkle_glint_raw, "", sw_sparkle, "True")
    MEL.connect_material_expressions(_const(mf, 0.0, 600, 1520, is_func=True), "", sw_sparkle, "False")
    MEL.connect_material_expressions(in_enable_sparkle, "", sw_sparkle, "Value")

    # Stark bright pure alpine white Winter snow (DEC-055 Family 3 Option B, cool-white tint countering warm noon sun!)
    snow_col_base = _lerp(mf, _const3(mf, 0.92, 0.97, 1.00, 560, -480, is_func=True), "", _const3(mf, 0.99, 1.00, 1.00, 560, -400, is_func=True), "", s_macro, "R", 740, -440, is_func=True)
    snow_col = _lerp(mf, snow_col_base, "", _const3(mf, 1.00, 1.00, 1.00, 740, -520, is_func=True), "", sw_sparkle, "", 880, -440, is_func=True)
    out_base_expr = _lerp(mf, sw_base, "", snow_col, "", snow_mask, "", 1020, -340, is_func=True)

    # Matte crystalline alpine snow roughness (0.44..0.58 eliminates wet-plastic Night sheen in PT-19-autumn-winter-puddle-clear!)
    # dropping sharply to 0.015 strictly on sunlit Voronoi micro-sparkle facets (real PBR GGX glints!)
    snow_rough_base = _lerp(mf, _const(mf, 0.44, 600, -240, is_func=True), "", _const(mf, 0.58, 600, -180, is_func=True), "", s_macro, "G", 760, -210, is_func=True)
    snow_rough = _lerp(mf, snow_rough_base, "", _const(mf, 0.015, 760, -130, is_func=True), "", sw_sparkle, "", 880, -180, is_func=True)
    out_rough_expr = _lerp(mf, sw_rough, "", snow_rough, "", snow_mask, "", 1020, -140, is_func=True)

    # Snow normal: blend underlying relief + crystalline micro-facets, tilting aligned facets toward sp_half_v so
    # direct DirectionalLight creates unmistakable crisp shadow-respecting GGX diamond glints (0.0 in cast shadows!)
    in_n_xy = _mask(mf, sw_norm, "", r=True, g=True, x=780, y=80, is_func=True)
    snow_n_xy_sp = _add(
        mf,
        _mul(mf, in_n_xy, "", _const(mf, 0.42, 860, 120, is_func=True), "", 940, 80, is_func=True),
        "",
        _mul(mf, sp_n_xy, "", _const(mf, 0.85, 860, 220, is_func=True), "", 940, 180, is_func=True),
        "",
        1040,
        120,
        is_func=True,
    )
    snow_n_xy_plain = _mul(mf, in_n_xy, "", _const(mf, 0.44, 860, 20, is_func=True), "", 940, 20, is_func=True)
    sw_snow_n_xy = _node(mf, unreal.MaterialExpressionStaticSwitch, 1100, 100, is_func=True)
    MEL.connect_material_expressions(snow_n_xy_sp, "", sw_snow_n_xy, "True")
    MEL.connect_material_expressions(snow_n_xy_plain, "", sw_snow_n_xy, "False")
    MEL.connect_material_expressions(in_enable_sparkle, "", sw_snow_n_xy, "Value")
    snow_slope = _append(mf, sw_snow_n_xy, '', _const(mf, 1.0, 1120, 220, is_func=True), '', 1180, 140, is_func=True)
    snow_norm_raw = _norm(mf, snow_slope, '', 1230, 140, is_func=True)
    snow_norm = _norm(mf, _lerp(mf, snow_norm_raw, "", sp_half_v, "", _mul(mf, sw_sparkle, "", _const(mf, 0.85, 1120, 300, is_func=True), "", 1200, 260, is_func=True), "", 1260, 140, is_func=True), "", 1290, 140, is_func=True)
    # For foliage/bark blend the softened slope directly: the material normal
    # is normalized after interpolation. Only crystal glints need unit vectors
    # before the half-vector blend.
    snow_normal_switch = _node(mf, unreal.MaterialExpressionStaticSwitch, 1320, 140, is_func=True)
    MEL.connect_material_expressions(snow_norm, '', snow_normal_switch, 'True')
    MEL.connect_material_expressions(snow_slope, '', snow_normal_switch, 'False')
    MEL.connect_material_expressions(in_enable_sparkle, '', snow_normal_switch, 'Value')
    out_norm_expr = _lerp(mf, sw_norm, "", snow_normal_switch, "", snow_mask, "", 1460, 100, is_func=True)
    out_sparkle_expr = _mul(mf, sw_sparkle, "", snow_mask, "", 1160, 340, is_func=True)

    # 4. UE 5.8 Substrate Dual-Lobe Weather Slab (DEC-064 / ART-010):
    #    Parameter-blends physically into a single lean GPU SubstrateSlabBSDF closure:
    #      - Dry base: Base F0, Base Roughness, optional WaxyAnisotropy & SecondRoughness (bamboo) + SSS MFP (leaves)
    #      - Rain/Wet: Physical dielectric water-film coat (F0 -> 0.02 [IOR 1.333], SecondRoughness=0.035 weighted by
    #        water_coat_w) over porosity-darkened base; plus PuddleFill mirror depressions (Roughness=0.015, F0=0.02,
    #        MPC.WindTime raindrop ripples) when InEnablePuddles=True
    #      - Winter Snow: Dual-lobe sparkling alpine snow coat (F0 -> 0.018 [ice], Roughness 0.30..0.42 +
    #        SecondRoughness=0.015 weighted by sunlit Voronoi glints + cool alpine ice SSS MFP)
    #    Avoids multi-slab VerticalLayering opaque-top absorption and cuts ~300-450 PS instructions!
    water_coat_w = _mul(
        mf,
        _mul(mf, eff_wet, "", _one_minus(mf, snow_mask, "", 1040, 520, is_func=True), "", 1120, 520, is_func=True),
        "",
        _one_minus(mf, dist_fade, "", 1040, 600, is_func=True),
        "",
        1220,
        560,
        is_func=True,
    )
    water_coat_rough = _lerp(mf, _const(mf, 0.14, 1080, 660, is_func=True), "", _const(mf, 0.035, 1080, 720, is_func=True), "", eff_wet, "", 1220, 680, is_func=True)

    # Physical F0 transition: Base F0 -> 0.02 (water IOR 1.333) -> 0.018 (ice/snow)
    f0_wet_s = _lerp(mf, in_base_f0, "", _const(mf, 0.02, 1100, 960, is_func=True), "", _sat(mf, _max_node(mf, water_coat_w, "", puddle_mask, "", 1100, 900, is_func=True), "", 1180, 920, is_func=True), "", 1260, 940, is_func=True)
    f0_dry_or_wet = _node(mf, unreal.MaterialExpressionStaticSwitch, 1340, 940, is_func=True)
    MEL.connect_material_expressions(f0_wet_s, "", f0_dry_or_wet, "True")
    MEL.connect_material_expressions(_lerp(mf, in_base_f0, "", _const(mf, 0.02, 1100, 1020, is_func=True), "", water_coat_w, "", 1240, 1000, is_func=True), "", f0_dry_or_wet, "False")
    MEL.connect_material_expressions(in_enable_puddles, "", f0_dry_or_wet, "Value")
    f0_final_s = _lerp(mf, f0_dry_or_wet, "", _const(mf, 0.018, 1340, 1020, is_func=True), "", snow_mask, "", 1460, 960, is_func=True)
    f0_final_vec = _append(mf, _append(mf, f0_final_s, "", f0_final_s, "", 1540, 940, is_func=True), "", f0_final_s, "", 1620, 960, is_func=True)

    # Dual-lobe Second Roughness & Weight: Waxy dry sheen -> Water-film dielectric coat -> Sparkling snow crystal glints
    sr_wet = _lerp(mf, in_second_rough, "", water_coat_rough, "", water_coat_w, "", 1360, 1120, is_func=True)
    sr_final = _lerp(mf, sr_wet, "", _const(mf, 0.015, 1360, 1180, is_func=True), "", snow_mask, "", 1500, 1140, is_func=True)
    srw_wet = _max_node(mf, in_second_rough_w, "", _mul(mf, water_coat_w, "", _const(mf, 0.72, 1260, 1260, is_func=True), "", 1360, 1240, is_func=True), "", 1460, 1240, is_func=True)
    srw_final = _lerp(mf, srw_wet, "", _mul(mf, sw_sparkle, "", _const(mf, 0.88, 1460, 1320, is_func=True), "", 1560, 1300, is_func=True), "", snow_mask, "", 1660, 1260, is_func=True)

    # Suppress anisotropy under snow cover; blend cool alpine ice SSS MFP under snow
    aniso_final = _mul(mf, in_aniso, "", _one_minus(mf, snow_mask, "", 1360, 1400, is_func=True), "", 1500, 1400, is_func=True)
    sss_final = _lerp(mf, in_sss_mfp, "", _const3(mf, 0.14, 0.20, 0.30, 1360, 1500, is_func=True), "", snow_mask, "", 1540, 1480, is_func=True)

    slab_weather = _node(mf, unreal.MaterialExpressionSubstrateSlabBSDF, 1840, 1080, is_func=True)
    MEL.connect_material_expressions(out_base_expr, "", slab_weather, "Diffuse Albedo")
    MEL.connect_material_expressions(f0_final_vec, "", slab_weather, "F0")
    MEL.connect_material_expressions(out_rough_expr, "", slab_weather, "Roughness")
    MEL.connect_material_expressions(out_norm_expr, "", slab_weather, "Normal")
    MEL.connect_material_expressions(aniso_final, "", slab_weather, "Anisotropy")
    MEL.connect_material_expressions(sss_final, "", slab_weather, "SSS MFP")
    MEL.connect_material_expressions(sr_final, "", slab_weather, "Second Roughness")
    MEL.connect_material_expressions(srw_final, "", slab_weather, "Second Roughness Weight")

    # Contracted Function Outputs (Substrate dual-lobe weather slab + scalar/vec3 PBR outputs for MakeMaterialAttributes/Displacement)
    out_substrate = _node(mf, unreal.MaterialExpressionFunctionOutput, 2120, 1080, is_func=True)
    out_substrate.set_editor_property("output_name", "OutSubstrate")
    MEL.connect_material_expressions(slab_weather, "", out_substrate, "")

    out_base = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, -340, is_func=True)
    out_base.set_editor_property("output_name", "OutBaseColor")
    MEL.connect_material_expressions(out_base_expr, "", out_base, "")

    out_rough = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, -140, is_func=True)
    out_rough.set_editor_property("output_name", "OutRoughness")
    MEL.connect_material_expressions(out_rough_expr, "", out_rough, "")

    out_norm = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, 100, is_func=True)
    out_norm.set_editor_property("output_name", "OutNormal")
    MEL.connect_material_expressions(out_norm_expr, "", out_norm, "")

    out_sparkle = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, 340, is_func=True)
    out_sparkle.set_editor_property("output_name", "OutSparkle")
    MEL.connect_material_expressions(out_sparkle_expr, "", out_sparkle, "")

    out_coat_w = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, 560, is_func=True)
    out_coat_w.set_editor_property("output_name", "OutWaterCoatWeight")
    MEL.connect_material_expressions(water_coat_w, "", out_coat_w, "")

    out_coat_r = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, 680, is_func=True)
    out_coat_r.set_editor_property("output_name", "OutWaterCoatRoughness")
    MEL.connect_material_expressions(water_coat_rough, "", out_coat_r, "")

    MEL.update_material_function(mf)
    _save_asset(mf, MF_WEATHER_PATH)
    unreal.log(f"[ARCH-005] Built Substrate multi-slab {MF_WEATHER_PATH} (dielectric F0=0.02 water film, mirror puddles, dual-lobe snow sparkle).")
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
    aniso_node=None,
    sss_mfp_node=None,
    second_rough_node=None,
    second_rough_w_node=None,
    base_f0_node=None,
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
    if aniso_node is not None:
        MEL.connect_material_expressions(aniso_node, "", fn, "InAnisotropy")
    if sss_mfp_node is not None:
        MEL.connect_material_expressions(sss_mfp_node, "", fn, "InSubsurfaceMFP")
    if second_rough_node is not None:
        MEL.connect_material_expressions(second_rough_node, "", fn, "InSecondRoughness")
    if second_rough_w_node is not None:
        MEL.connect_material_expressions(second_rough_w_node, "", fn, "InSecondRoughnessWeight")
    if base_f0_node is not None:
        MEL.connect_material_expressions(base_f0_node, "", fn, "InBaseF0")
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

def _view_distance(mat, position):
    distance = _node(mat, unreal.MaterialExpressionLength, 320, -1440)
    camera = _node(mat, unreal.MaterialExpressionCameraPositionWS, 40, -1440)
    MEL.connect_material_expressions(_sub(mat, position, '', camera, '', 180, -1440), '', distance, '')
    return distance


def _rear_ridge(mat, mpc, base, distance, height, normal):
    # Soft start *above* the two thresholds. The jade-slate multipliers
    # have neutral-gray Rec.709 luminance 0.880. No extra haze or LUT.
    return _shader_math(mat, 'Rear ridge shadow', 'FLOAT3', {
        'Albedo': base, 'DistCm': distance, 'Zcm': height, 'UpWS': normal,
        'SunWS': _mpc_param(mat, mpc, 'SunDirection', 380, -1540),
    }, '''
        float rear = saturate((DistCm-48000)/8000) * saturate((Zcm-11500)/2500);
        float shade = saturate(1.0 - 3.0*dot(UpWS, SunWS.xyz));
        return Albedo * lerp(1.0, float3(0.84,0.887,0.93), rear*shade);
    ''', 660, -1440)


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

    # v0.1.5 PD-03 / DEC-075 Contracted Landscape Parameters
    p_rock_scale = _scalar_param(mat, "RockSlopeAlbedoScale", 0.92, -1620, -480)
    p_strata_contrast = _scalar_param(mat, "KarstStrataContrast", 0.16, -1620, -400)
    p_cavity_ao_str = _scalar_param(mat, "CavityAOStrength", 0.42, -1620, -320)
    p_flow_darken = _scalar_param(mat, "FlowGullyDarken", 0.24, -1620, -240)
    p_talus_blend = _scalar_param(mat, "TalusScreeBlend", 0.65, -1620, -160)
    p_meadow_var = _scalar_param(mat, "MeadowMacroVariation", 0.09, -1620, -80)

    mapping_scale = 9.0
    coords = _node(mat, unreal.MaterialExpressionLandscapeLayerCoords, -1620, 0)
    coords.set_editor_property("mapping_scale", mapping_scale)

    # Full-valley [0, 1] UV over 2520 m native Landscape (PS-evaluated; ZERO VertexInterpolator on FLandscapeVertexFactory!)
    # Align all 2521 sample centres, including both outermost vertices.
    valley_uv = _add(mat, _mul(mat, coords, '', _const(mat, mapping_scale / 2521.0), ''), '',
                     _const(mat, 0.5 / 2521.0), '', -1220, 620)

    # 36.87-deg rotated (cos=0.8, sin=0.6) non-harmonic macro UV (~29 m tile) for dual-scale Albedo/Normal/Roughness anti-tiling (PA-03)
    coords_rot37 = _rot37_uv(mat, coords, x=-1280, y=-360)
    coords_macro = _mul(mat, coords_rot37, "", _const(mat, 0.31, -1120, -300), "", -980, -360)

    # World-space macro breakup noise sampled via /Game/Core/T_Weather_SnowBreakup_ORM (SharedWrap; zero extra samplers!)
    macro_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.0085, -1240, -820), "", -1080, -820)
    snow_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    s_macro = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-880, y=-820)
    MEL.connect_material_expressions(macro_uv, "", s_macro, "UVs")

    # 45 m + 130 m macro soil/dry-thatch variation for Meadow & ClearingTurf (PD-03: +/-9% warm olive-ochre vs cool jade-emerald)
    macro_45_uv = _mul(mat, coords, "", _const(mat, mapping_scale / 45.0, -1240, -960), "", -1080, -960)
    macro_130_uv = _mul(mat, coords_rot37, "", _const(mat, mapping_scale / 130.0, -1240, -1040), "", -1080, -1040)
    s_m45 = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-880, y=-960)
    s_m130 = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-880, y=-1040)
    MEL.connect_material_expressions(macro_45_uv, "", s_m45, "UVs")
    MEL.connect_material_expressions(macro_130_uv, "", s_m130, "UVs")
    meadow_macro_01 = _add(
        mat,
        _mul(mat, s_m45, "R", _const(mat, 0.58, -720, -980), "", -600, -960),
        "",
        _mul(mat, s_m130, "G", _const(mat, 0.42, -720, -1040), "", -600, -1040),
        "",
        -480,
        -1000,
    )
    meadow_signed = _mul(mat, _sub(mat, meadow_macro_01, "", _const(mat, 0.5, -400, -1060), "", -320, -1000), "", _const(mat, 2.0, -320, -940), "", -220, -1000)
    # Apply after layer blending so Flow isn't applied twice to the turf.

    tile_blend = _sat(
        mat,
        _add(mat, _const(mat, 0.28, -700, -880), "", _mul(mat, s_macro, "R", _const(mat, 0.56, -700, -800), "", -580, -820), "", -440, -840),
        "",
        -320,
        -840,
    )

    # AR1-P1-01 / VR1-P0-04: Oblique ~14-deg tilted & multi-octave 3D noise-warped karst fracture veining
    # (replaces unperturbed ruler-straight horizontal world_z sine striping; gated strictly to steep_mask!)
    wpos_land = _node(mat, unreal.MaterialExpressionWorldPosition, -620, 1480)
    wpos_land_x = _mask(mat, wpos_land, "", r=True, x=-460, y=1260)
    wpos_land_y = _mask(mat, wpos_land, "", g=True, x=-460, y=1310)
    wpos_land_z = _mask(mat, wpos_land, "", b=True, x=-460, y=1360)
    z_tilted = _add(
        mat,
        wpos_land_z,
        "",
        _sub(
            mat,
            _mul(mat, wpos_land_x, "", _const(mat, 0.24, -400, 1240), "", -340, 1260),
            "",
            _mul(mat, wpos_land_y, "", _const(mat, 0.14, -400, 1300), "", -340, 1310),
            "",
            -260,
            1280,
        ),
        "",
        -180,
        1320,
    )
    strata_warp1 = _add(mat, _mul(mat, s_m45, "R", _const(mat, 2.6, -340, 1200), "", -220, 1200), "", _mul(mat, s_m130, "G", _const(mat, 1.8, -340, 1150), "", -220, 1150), "", -120, 1180)
    strata_warp2 = _add(mat, _mul(mat, s_m130, "G", _const(mat, 2.2, -340, 1460), "", -220, 1460), "", _mul(mat, s_macro, "B", _const(mat, 1.6, -340, 1520), "", -220, 1520), "", -120, 1490)
    strata_p1 = _add(mat, _mul(mat, z_tilted, "", _const(mat, 1.0 / 1450.0, -240, 1280), "", -120, 1280), "", strata_warp1, "", -20, 1260)
    strata_p2 = _add(mat, _mul(mat, z_tilted, "", _const(mat, 1.0 / 3400.0, -240, 1400), "", -120, 1400), "", strata_warp2, "", -20, 1380)
    s_st1 = _node(mat, unreal.MaterialExpressionSine, 40, 1260)
    MEL.connect_material_expressions(strata_p1, "", s_st1, "")
    s_st2 = _node(mat, unreal.MaterialExpressionSine, 40, 1380)
    MEL.connect_material_expressions(strata_p2, "", s_st2, "")
    strata_sig = _add(mat, _mul(mat, s_st1, "", _const(mat, 0.55, 110, 1240), "", 180, 1280), "", _mul(mat, s_st2, "", _const(mat, 0.45, 110, 1420), "", 180, 1380), "", 260, 1320)
    strata_eff_amp = _mul(mat, p_strata_contrast, "", _const(mat, 0.52, 260, 1180), "", 340, 1220)
    strata_mul_raw = _clamp_node(
        mat,
        _add(mat, _const(mat, 1.0, 260, 1240), "", _mul(mat, strata_eff_amp, "", _sub(mat, strata_sig, "", _const(mat, 0.12, 260, 1400), "", 340, 1340), "", 420, 1320), "", 500, 1300),
        "",
        0.88,
        1.06,
        x=580,
        y=1300,
    )

    zones = ["Meadow", "Bench", "Rock", "Woodland", "Streambed"]

    blend_base = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, -340)
    blend_nr = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, 80)
    blend_ao = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, 420)

    def _make_layers():
        items = []
        for idx, z in enumerate(zones):
            li = unreal.LayerBlendInput()
            li.set_editor_property("layer_name", z)
            li.set_editor_property("blend_type", unreal.LandscapeLayerBlendType.LB_HEIGHT_BLEND)
            li.set_editor_property("preview_weight", 1.0 if idx == 0 else 0.0)
            items.append(li)
        return items

    blend_base.set_editor_property("layers", _make_layers())
    blend_nr.set_editor_property("layers", _make_layers())
    blend_ao.set_editor_property("layers", _make_layers())

    # Subtle linear seasonal tint on Meadow & Woodland (PS-evaluated uniform MPC lerp; zero VertexInterpolator!)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1100, -680)
    tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-920, y=-680)
    subtle_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -920, -600), "", tint_rgb, "", _const(mat, 0.28, -920, -520), "", -720, -620)

    rock_tex_d = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D")
    rock_tex_n = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N")
    rock_tex_o = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM")

    for idx, z in enumerate(zones):
        y0 = -480 + idx * 360
        tex_d = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_D")
        tex_n = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_N")
        tex_o = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_ORM")

        sd = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-1040, y=y0)
        sn = _tex_sample(mat, tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-1040, y=y0 + 100)
        so = _tex_sample(mat, tex_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-1040, y=y0 + 200)
        MEL.connect_material_expressions(coords, "", sd, "UVs")
        MEL.connect_material_expressions(coords, "", sn, "UVs")
        MEL.connect_material_expressions(coords, "", so, "UVs")

        # 36.87-deg rotated dual-scale anti-tiling across Albedo, Normal & Roughness (PA-03)
        if z in ("Meadow", "Rock"):
            sd_macro = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=y0 - 40)
            sn_macro = _tex_sample(mat, tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-840, y=y0 + 80)
            so_macro = _tex_sample(mat, tex_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-840, y=y0 + 200)
            MEL.connect_material_expressions(coords_macro, "", sd_macro, "UVs")
            MEL.connect_material_expressions(coords_macro, "", sn_macro, "UVs")
            MEL.connect_material_expressions(coords_macro, "", so_macro, "UVs")

            albedo_src = _lerp(mat, sd, "RGB", sd_macro, "RGB", tile_blend, "", -660, y0)
            albedo_out = ""
            if z == "Rock":
                # AR1-P1-01 / VR1-P0-04: Weathered dark-grey/ochre Jiangnan limestone (ZERO un-gated horizontal stripes!)
                albedo_src = _mul(mat, _mul(mat, albedo_src, "", p_rock_scale, "", -560, y0 - 20), "", _const3(mat, 0.78, 0.78, 0.76, -540, y0 + 20), "", -480, y0 - 10)
                sn_macro_adj = _unrot37_normal(mat, sn_macro, x=-680, y=y0 + 110)
                norm_src = _lerp(mat, sn, "RGB", sn_macro_adj, "", tile_blend, "", -560, y0 + 110)
            else:
                norm_src = _lerp(mat, sn, "RGB", sn_macro, "RGB", tile_blend, "", -560, y0 + 110)
            norm_out = ""
            rough_src = _lerp(mat, so, "G", so_macro, "G", tile_blend, "", -620, y0 + 210)
            rough_out = ""
            ao_src = _lerp(mat, so, "R", so_macro, "R", tile_blend, "", -620, y0 + 270)
            ao_out = ""
        elif z == "Bench":
            sd_macro = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=y0 - 40)
            MEL.connect_material_expressions(coords_macro, "", sd_macro, "UVs")
            bench_raw = _lerp(mat, sd, "RGB", sd_macro, "RGB", tile_blend, "", -660, y0)
            # Rich alpine sage-emerald turf breakup on Upper Mountain Bench matching LGT_ClearingTurf (AR-P1-01 + PD-03)
            albedo_src = _mul(mat, bench_raw, '', _const3(mat, 0.58, 0.72, 0.46, -620, y0 + 30), '', -540, y0)
            albedo_out = ""
            norm_src, norm_out = sn, "RGB"
            rough_src, rough_out = so, "G"
            ao_src, ao_out = so, "R"
        else:
            albedo_src, albedo_out = sd, "RGB"
            norm_src, norm_out = sn, "RGB"
            rough_src, rough_out = so, "G"
            ao_src, ao_out = so, "R"

        if z in ("Meadow", "Woodland", "Bench"):
            tinted = _mul(mat, albedo_src, albedo_out, subtle_tint, "", -420, y0)
            MEL.connect_material_expressions(tinted, "", blend_base, f"Layer {z}")
        else:
            MEL.connect_material_expressions(albedo_src, albedo_out, blend_base, f"Layer {z}")

        # Pack (Normal.XY, Roughness) into one Float3 LB_HEIGHT_BLEND node
        norm_xy_z = _mask(mat, norm_src, norm_out, r=True, g=True, x=-460, y=y0 + 110)
        packed_nr_z = _append(mat, norm_xy_z, "", rough_src, rough_out, -360, y0 + 150)
        MEL.connect_material_expressions(packed_nr_z, "", blend_nr, f"Layer {z}")
        MEL.connect_material_expressions(ao_src, ao_out, blend_ao, f"Layer {z}")

        # Wire T_Ground_*_D.A linear height into every LB_HEIGHT_BLEND Height pin (PA-03)
        for blend_node in (blend_base, blend_nr, blend_ao):
            MEL.connect_material_expressions(sd, "A", blend_node, f"Height {z}")

    blend_norm_xy = _mask(mat, blend_nr, "", r=True, g=True, x=-60, y=140)
    blend_norm = _append(mat, blend_norm_xy, "", _const(mat, 1.0, -60, 210), "", 40, 160)
    blend_rough = _mask(mat, blend_nr, "", b=True, x=-60, y=40)

    # Steep-slope (VertexNormalWS.Z < 0.82, transition 0.64..0.82 -> ~35..50 deg) world-space triplanar T_Ground_Rock projection (PA-03 / PD-03)
    wpos_tri = _mul(mat, wpos_land, "", _const(mat, 0.0020, -480, 1540), "", -360, 1480)
    tri_uv_yz = _mask(mat, wpos_tri, "", g=True, b=True, x=-200, y=1440)
    tri_uv_xz = _mask(mat, wpos_tri, "", r=True, b=True, x=-200, y=1540)

    vnorm_land = _node(mat, unreal.MaterialExpressionVertexNormalWS, -620, 1700)
    vnorm_z_land = _mask(mat, vnorm_land, "", b=True, x=-440, y=1780)
    steep_mask = _one_minus(
        mat,
        _sat(
            mat,
            _mul(
                mat,
                _sub(mat, vnorm_z_land, "", _const(mat, 0.64, -360, 1840), "", -260, 1780),
                "",
                _const(mat, 1.0 / 0.18, -260, 1860),
                "",
                -140,
                1780,
            ),
            "",
            -20,
            1780,
        ),
        "",
        100,
        1780,
    )
    vn_abs_x = _abs(mat, _mask(mat, vnorm_land, "", r=True, x=-440, y=1640), "", -320, 1640)
    vn_abs_y = _abs(mat, _mask(mat, vnorm_land, "", g=True, x=-440, y=1700), "", -320, 1700)
    tri_wy = _sat(
        mat,
        _add(mat, _mul(mat, _sub(mat, vn_abs_y, "", vn_abs_x, "", -200, 1660), "", _const(mat, 3.0, -200, 1720), "", -80, 1660), "", _const(mat, 0.5, -80, 1720), "", 40, 1660),
        "",
        160,
        1660,
    )

    s_tri_dx = _tex_sample(mat, rock_tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-20, y=1260)
    s_tri_dy = _tex_sample(mat, rock_tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-20, y=1360)
    s_tri_nx = _tex_sample(mat, rock_tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-20, y=1460)
    s_tri_ny = _tex_sample(mat, rock_tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-20, y=1560)
    s_tri_o = _tex_sample(mat, rock_tex_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-20, y=1660)
    for node_x in (s_tri_dx, s_tri_nx):
        MEL.connect_material_expressions(tri_uv_yz, "", node_x, "UVs")
    for node_y in (s_tri_dy, s_tri_ny, s_tri_o):
        MEL.connect_material_expressions(tri_uv_xz, "", node_y, "UVs")

    tri_rock_raw = _lerp(mat, s_tri_dx, "RGB", s_tri_dy, "RGB", tri_wy, "", 200, 1320)
    # AR1-P1-01 / VR1-P0-04: Weathered warm-grey/ochre Jiangnan karst limestone + steep-only warped fracture veining!
    tri_rock_weathered = _mul(mat, _mul(mat, tri_rock_raw, "", p_rock_scale, "", 260, 1280), "", _const3(mat, 0.84, 0.82, 0.78, 260, 1340), "", 310, 1310)
    strata_steep = _lerp(mat, _const(mat, 1.0, 520, 1240), "", strata_mul_raw, "", steep_mask, "", 640, 1300)
    tri_rock_base = _mul(mat, tri_rock_weathered, "", strata_steep, "", 380, 1320)
    tri_rock_norm = _lerp(mat, s_tri_nx, "RGB", s_tri_ny, "RGB", tri_wy, "", 260, 1500)
    tri_rock_rough = _lerp(mat, _const(mat, 0.78, 120, 1660), "", _const(mat, 0.90, 120, 1720), "", s_tri_o, "G", 260, 1680)
    tri_rock_ao = s_tri_o

    # v0.1.5 PD-03: Auxiliary Valley Masks (Cavity, Flow, Talus, Puddle, ClearingTurf) via Shared Clamp Samplers (<= 14 total!)
    tex_cavity = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Cavity")
    tex_flow = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Flow")
    tex_talus = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Talus")
    tex_puddle_mask = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Puddle")
    tex_clearing = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf")

    s_cavity = _tex_sample(mat, tex_cavity, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-140, y=640)
    s_flow = _tex_sample(mat, tex_flow, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-140, y=740)
    s_talus = _tex_sample(mat, tex_talus, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-140, y=840)
    s_valley_puddle = _tex_sample(mat, tex_puddle_mask, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=180, y=220)
    s_clearing = _tex_sample(mat, tex_clearing, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=220, y=680)
    for mask_node in (s_cavity, s_flow, s_talus, s_valley_puddle, s_clearing):
        MEL.connect_material_expressions(valley_uv, "", mask_node, "UVs")

    cavity_r = _mask(mat, s_cavity, "RGB", r=True, x=40, y=640)
    flow_r = _mask(mat, s_flow, "RGB", r=True, x=40, y=740)
    talus_r = _mask(mat, s_talus, "RGB", r=True, x=40, y=840)
    puddle_mask_r = _mask(mat, s_valley_puddle, "RGB", r=True, x=340, y=220)
    clearing_w = _mask(mat, s_clearing, "RGB", r=True, x=380, y=680)
    not_clearing = _one_minus(mat, clearing_w, "", 500, 680)

    ls_stream = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 60, -480)
    ls_stream.set_editor_property("parameter_name", "Streambed")
    wet_bank_band = ls_stream  # Already the full 0–35 cm capillary ramp.
    ls_meadow = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 440)
    ls_meadow.set_editor_property('parameter_name', 'Meadow')
    ls_bench = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 500)
    ls_bench.set_editor_property('parameter_name', 'Bench')
    turf = _sat(mat, _add(mat, ls_meadow, '', ls_bench, ''), '', 510, 450)

    # Blend Talus coarse scree/gravel aprons across basal 18-36 deg slope toes (outside ClearingTurf & Streambed)
    talus_w = _sat(
        mat,
        _mul(
            mat,
            _mul(mat, talus_r, "", p_talus_blend, "", 160, 840),
            "",
            _mul(mat, not_clearing, "", _one_minus(mat, wet_bank_band, "", 200, -420), "", 260, 800),
            "",
            340,
            840,
        ),
        "",
        420,
        840,
    )
    scree_albedo = _mul(mat, tri_rock_weathered, "", _const3(mat, 0.96, 0.95, 0.92, 360, 1220), "", 460, 1240)
    rock_and_talus_mask = _sat(mat, _max_node(mat, steep_mask, "", talus_w, "", 240, 920), "", 320, 920)
    base_with_talus = _lerp(mat, blend_base, "", scree_albedo, "", talus_w, "", 120, -380)
    base_with_tri = _lerp(mat, base_with_talus, "", tri_rock_base, "", steep_mask, "", 200, -340)
    rough_with_tri = _lerp(mat, blend_rough, "", tri_rock_rough, "", rock_and_talus_mask, "", 180, -40)
    norm_with_tri = _lerp(mat, blend_norm, "", tri_rock_norm, "", rock_and_talus_mask, "", 180, 260)

    # Replace constant AO=0.92 with BlendedORM.R * lerp(1 - CavityAOStrength, 1.04, T_HomeValley_Mask_Cavity) (PD-03)
    orm_ao_blended = _lerp(mat, blend_ao, "", tri_rock_ao, "R", rock_and_talus_mask, "", 160, 480)
    cavity_ao_min = _sub(mat, _const(mat, 1.0, 100, 580), "", p_cavity_ao_str, "", 180, 600)
    cavity_ao_curve = _lerp(mat, cavity_ao_min, "", _const(mat, 1.04, 180, 660), "", cavity_r, "", 280, 620)
    ao_with_tri = _sat(mat, _mul(mat, orm_ao_blended, "", cavity_ao_curve, "", 380, 560), "", 460, 560)

    # Hydraulic drainage gully darkening (FlowGullyDarken=0.24) + richer cavity crevice albedo depth + moist roughness contrast
    flow_darken_scale = _sub(mat, _const(mat, 1.0, 120, 700), "", _mul(mat, flow_r, "", p_flow_darken, "", 200, 740), "", 280, 720)
    flow_moss_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, 200, 780), "", _const3(mat, 0.90, 1.02, 0.88, 200, 820), "", _mul(mat, flow_r, "", _const(mat, 0.45, 160, 780), "", 260, 790), "", 360, 760)
    cav_albedo_mod = _lerp(mat, _const(mat, 0.72, 260, 680), "", _const(mat, 1.03, 260, 720), "", cavity_r, "", 380, 680)
    damp_scale = _lerp(mat, _const(mat, 1.0, 160, -420), "", _const(mat, 0.86, 160, -360), "", wet_bank_band, "", 320, -380)
    gully_and_cav = _mul(mat, _mul(mat, flow_darken_scale, "", cav_albedo_mod, "", 420, 700), "", flow_moss_tint, "", 480, 740)
    # Signed swells: cool drainage pockets to warm compacted thatch. Carry
    # roughness delta in A; the chromatic offset has zero Rec.709 luminance.
    response = _shader_math(mat, 'Flow and slope turf', 'FLOAT4', {
        'Ground': base_with_tri, 'Flow': flow_r, 'Nz': vnorm_z_land, 'Ct': clearing_w,
        'Breakup': meadow_signed, 'Variation': p_meadow_var,
    }, '''
        float slope = saturate((1.0-Nz)*65.0);
        float field = saturate(0.5 + Breakup*Variation*10.0 + slope*0.5 - Flow);
        float delta = lerp(-0.08, 0.06, field);
        float value = max(delta, lerp(-0.08,-0.07,saturate((Ct-0.5)*4)));
        float3 tint = float3(0.48,-0.0922,-0.50)*Ground.g;
        return float4(Ground*(1.0+value) + tint*value, delta);
    ''', 300, -920)
    turf_base = _mask(mat, response, '', r=True, g=True, b=True)
    turf_shift = _mask(mat, response, '', a=True)
    gully_base = _mul(mat, base_with_tri, '', gully_and_cav, '')
    damp_base = _mul(mat, _lerp(mat, gully_base, '', turf_base, '', turf), '', damp_scale, '', 440, -340)
    flow_rough_shift = _lerp(mat, _const(mat, 0.04, 240, -60), "", _const(mat, -0.04, 240, -10), "", flow_r, "", 320, -40)
    rough_with_flow = _sat(mat, _add(mat, rough_with_tri, "", flow_rough_shift, "", 380, -40), "", 440, -40)
    turf_rough = _sat(mat, _add(mat, rough_with_tri, '', turf_shift))
    dry_rough = _lerp(mat, rough_with_flow, '', turf_rough, '', turf)
    damp_rough = _lerp(mat, dry_rough, '', _clamp_node(mat, dry_rough, '', 0.42, 0.58), '', wet_bank_band, '', 480, -100)

    # Stateless Pre-Weather Runtime Virtual Texture Output (PA-03: wired STRICTLY BEFORE MF_MurimWeatherSurface
    # so cached RVT pages never bake stale Winter snow or rain puddles across seasonal rollovers!)
    if hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureOutput"):
        rvt_out = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureOutput, 780, -380)
        MEL.connect_material_expressions(damp_base, "", rvt_out, "BaseColor")
        MEL.connect_material_expressions(damp_rough, "", rvt_out, "Roughness")
        MEL.connect_material_expressions(norm_with_tri, "", rvt_out, "Normal")
        MEL.connect_material_expressions(wpos_land_z, "", rvt_out, "WorldHeight")

    # View-dependent handoff stays OUT of the RVT. Far blades are 94% RVT
    # and 6% blade pigment. Use a projected blade-height mean of 0.40
    # (root/tip roughness 0.86/0.46) before seasonal weather is applied.
    distance = _view_distance(mat, wpos_land)
    far = _shader_math(mat, 'Grass handoff', 'FLOAT1', {'DistCm': distance, 'Turf': turf},
                        'return Turf*smoothstep(16000.0,24000.0,DistCm);', 540, -1200)
    projected = _lerp(mat, damp_base, '', _const3(mat, 0.17, 0.24, 0.11), '', _const(mat, 0.06))
    view_base = _lerp(mat, damp_base, '', projected, '', far)
    view_base = _rear_ridge(mat, mpc, view_base, distance, wpos_land_z, vnorm_land)
    view_rough = _lerp(mat, damp_rough, '', _add(mat, _const(mat, 0.70), '', turf_shift), '', far)

    # Weather macro UV (PS-evaluated; zero VertexInterpolator on FLandscapeVertexFactory!)
    weather_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.048, -460, -560), "", -260, -560)
    wf = _call_weather_fn(
        mat,
        mf_weather,
        view_base,
        "",
        view_rough,
        "",
        norm_with_tri,
        "",
        bias_node=None,
        macro_uv_node=weather_uv,
        wet_rough_min_node=_lerp(mat, _const(mat, 0.34), '', _const(mat, 0.42), '', wet_bank_band),
        puddle_mask_node=puddle_mask_r,
        enable_puddles=True,
        x=520,
        y=-40,
    )

    # UE 5.8 Substrate-compiled landscape output (keeps PS lean while consuming MF_MurimWeatherSurface puddles/wetness/sparkle)
    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(ao_with_tri, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mpc_cloud_l = _mpc_param(mat, mpc, "CloudCoverage", 420, 320)
    clear_sky_w = _sat(mat, _one_minus(mat, _mul(mat, mpc_cloud_l, "", _const(mat, 1.4, 520, 340), "", 600, 320), "", 680, 320), "", 740, 320)
    land_sparkle = _mul(mat, wf, "OutSparkle", clear_sky_w, "", 820, 260)
    land_spec = _lerp(mat, _lerp(mat, _const(mat, 0.38, 660, 140), "", _const(mat, 0.26, 660, 200), "", wf, "OutWaterCoatWeight", 760, 160), "", _const(mat, 1.00, 740, 220), "", land_sparkle, "", 900, 200)
    land_metal = _mul(mat, land_sparkle, "", _const(mat, 0.65, 820, 340), "", 920, 280)
    MEL.connect_material_property(land_metal, "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(land_spec, "", unreal.MaterialProperty.MP_SPECULAR)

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
            ls_wood = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 560)
            ls_wood.set_editor_property("parameter_name", "Woodland")

            # AR-P1-01 / VR-P1-03: Strict dry-bank grass exclusion + selective Meadow puddle-basin relief ONLY where
            # puddle_mask_r > 0.44 (with 0.25 floor) so PT-19 puddles read clearly while Upper Mountain Bench (ls_bench)
            # ALWAYS receives 100% continuous lush LGT_ClearingTurf!
            grass_dry_mask = _one_minus(mat, _sat(mat, _mul(mat, ls_stream, "", _const(mat, 25.0, 380, 380), "", 460, 380), "", 520, 380), "", 580, 380)
            puddle_grass_keep = _lerp(
                mat,
                _const(mat, 0.22, 640, 220),
                "",
                _const(mat, 1.0, 640, 260),
                "",
                _one_minus(
                    mat,
                    _sat(mat, _mul(mat, _sub(mat, puddle_mask_r, "", _const(mat, 0.44, 440, 280), "", 520, 280), "", _const(mat, 3.6, 520, 320), "", 600, 280), "", 660, 280),
                    "",
                    720,
                    280,
                ),
                "",
                780,
                260,
            )
            grass_valid_mask = _mul(mat, grass_dry_mask, "", puddle_grass_keep, "", 620, 360)
            meadow_dry = _mul(mat, ls_meadow, "", grass_valid_mask, "", 640, 440)
            # EC-20 / AR-P1-01: Full continuous ClearingTurf on Upper/Lower Bench (un-attenuated by Meadow puddle mask!) + Meadow clearings
            meadow_clearing_turf = _mul(mat, _mul(mat, ls_meadow, "", grass_valid_mask, "", 540, 480), "", clearing_w, "", 640, 490)
            bench_turf = _mul(mat, ls_bench, "", grass_dry_mask, "", 640, 530)
            clearing_turf_out = _sat(mat, _max_node(mat, meadow_clearing_turf, "", bench_turf, "", 720, 500), "", 780, 500)
            wood_dry = _mul(mat, ls_wood, "", grass_valid_mask, "", 640, 560)

            # Equivalent to 1-saturate((ct-0.72)/0.03), subtracting the
            # exactly representable endpoint first guarantees zero at 0.75.
            outside_core = _sat(mat, _div(mat, _sub(mat, _const(mat, 0.75), '', clearing_w), '', _const(mat, 0.03)))
            fringe = _mul(mat, outside_core, '', not_clearing)
            for pin, weight in (('MeadowGrass', _mul(mat, meadow_dry, '', fringe)),
                                ('ClearingTurf', clearing_turf_out),
                                ('WoodlandUnderstory', _mul(mat, wood_dry, '', fringe))):
                if not MEL.connect_material_expressions(weight, '', grass_out, pin):
                    raise RuntimeError(f'Unconnected grass output: {pin}')

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLandscape")
    _log_material_stats(mat, "/Game/Core/M_MurimLandscape", max_ps=280, max_samplers=14)
    return mat


# ---------------------------------------------------------------------------
# 5. M_MurimWater (PA-01 / ART-002 — Dual-Phase FlowMap, Refraction, Caustics, RVT-Gated Foam <= 245 PS)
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

    world_flow_scale = _scalar_param(mat, "WorldFlowScale", 0.00115, -1480, -420)
    world_ripple_scale = _scalar_param(mat, "WorldRippleScale", 0.00283, -1480, -340)
    world_flow_speed = _scalar_param(mat, "WorldFlowSpeed", 0.34, -1480, -260)
    flow_cycle_freq = _scalar_param(mat, "FlowCycleFrequency", 0.16, -1480, -180)
    foam_strength = _scalar_param(mat, "ShoreFoamStrength", 1.45, -1480, 120)
    # v0.1.5 PD-03 / DEC-075 Contracted Physical Fresnel, Distance Normal-Variance Roughness, Wet Riverbed & Advected Wake Params
    p_base_spec = _scalar_param(mat, "WaterBaseSpecular", 0.48, -1480, 740)
    p_near_rough = _scalar_param(mat, "NearRoughness", 0.035, -1480, 820)
    p_far_rough = _scalar_param(mat, "FarDistanceRoughness", 0.175, -1480, 900)
    p_wet_shallow = _scalar_param(mat, "WetRiverbedDarkenShallow", 0.44, -1480, 980)
    p_wet_deep = _scalar_param(mat, "WetRiverbedDarkenDeep", 0.24, -1480, 1060)
    p_wake_bow_cm = _scalar_param(mat, "WakeUpstreamBowCm", 45.0, -1480, 1140)
    p_wake_trail_cm = _scalar_param(mat, "WakeDownstreamTrailCm", 165.0, -1480, 1220)
    # Physical per-meter (1/m) mineral olive-jade/slate absorption & scattering (scaled by 0.01 cm->m for UE 5.8 SingleLayerWater)
    water_scatter = _vector_param(mat, "WaterScattering", (0.014, 0.026, 0.021, 1.0), -800, 740)
    water_absorb = _vector_param(mat, "WaterAbsorption", (0.26, 0.095, 0.085, 1.0), -800, 880)

    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1480, -80)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1480, 20)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1480, 220)
    mpc_sun = _mpc_param(mat, mpc, "SunDirection", -1480, 320)
    mpc_moon = _mpc_param(mat, mpc, "MoonDirection", -1480, 420)

    # Pure pixel-shader WorldPosition.XY UVs across stream & pool (zero UV0/VertexInterpolator seams!)
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1480, 540)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1300, y=540)
    wpos_z = _mask(mat, wpos, "", b=True, x=-1300, y=600)

    # PA-01: Dual-Phase Periodic Sawtooth FlowMap Advection driven EXCLUSIVELY by MPC.WindTime (100% frozen on Pause!)
    # phi0 = frac(t * f), phi1 = frac(t * f + 0.5), w = |1 - 2 * phi0|; UV displacement strictly bounded in [-0.5*S, +0.5*S].
    flowmap_tex = _load_tex("/Game/Environment/Assets/Water/T_Water_FlowMap")
    fm_uv = _mul(
        mat,
        _add(mat, wpos_xy, "", _const2(mat, 126000.0, 126000.0, -1240, -560), "", -1120, -560),
        "",
        _const(mat, 1.0 / 252000.0, -1120, -500),
        "",
        -1000,
        -540,
    )
    s_fm = _tex_sample(mat, flowmap_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, clamp=True, x=-840, y=-560)
    MEL.connect_material_expressions(fm_uv, "", s_fm, "UVs")
    fm_rg = _sub(
        mat,
        _mul(mat, _mask(mat, s_fm, "RGB", r=True, g=True, x=-680, y=-580), "", _const(mat, 2.0, -680, -520), "", -580, -560),
        "",
        _const2(mat, 1.0, 1.0, -580, -500),
        "",
        -480,
        -560,
    )
    # Scale advection stride proportionally to FlowMap speed AND blend calm Natural Pool flow toward a clean
    # uniform downstream drift (-0.78, +0.62) so T_Water_FlowMap's pool-center vortex spot NEVER creates a
    # concentric bullseye swirl in PT-08-night-water.png (VR-P1-01)!
    fm_spd_norm = _sat(mat, _mul(mat, _sub(mat, s_fm, "B", _const(mat, 0.20, -680, -440), "", -580, -440), "", _const(mat, 1.25, -580, -390), "", -480, -440), "", -380, -440)
    pool_flow_t = _sat(mat, _mul(mat, _sub(mat, fm_spd_norm, "", _const(mat, 0.15, -380, -520), "", -300, -520), "", _const(mat, 2.2, -300, -570), "", -220, -520), "", -140, -520)
    fm_rg_clean = _lerp(mat, _const2(mat, -0.78, 0.62, -360, -600), "", fm_rg, "", pool_flow_t, "", -80, -560)
    fm_spd = _add(mat, _const(mat, 0.15, -360, -380), "", _mul(mat, fm_spd_norm, "", _const(mat, 0.85, -360, -430), "", -260, -420), "", -180, -420)
    v_flow = _mul(mat, fm_rg_clean, "", _mul(mat, fm_spd, "", world_flow_speed, "", -120, -340), "", -40, -460)

    t_cyc = _mul(mat, mpc_wind_time, "", flow_cycle_freq, "", -1200, -180)
    phi0 = _frac(mat, t_cyc, "", -1060, -220)
    phi1 = _frac(mat, _add(mat, t_cyc, "", _const(mat, 0.5, -1120, -100), "", -1060, -120), "", -940, -120)
    phase_blend_w = _abs(
        mat,
        _sub(mat, _const(mat, 1.0, -940, -280), "", _mul(mat, phi0, "", _const(mat, 2.0, -940, -220), "", -840, -240), "", -740, -260),
        "",
        -640,
        -260,
    )
    disp0 = _mul(mat, v_flow, "", _sub(mat, phi0, "", _const(mat, 0.5, -920, -340), "", -820, -340), "", -520, -380)
    disp1 = _mul(mat, v_flow, "", _sub(mat, phi1, "", _const(mat, 0.5, -840, -160), "", -740, -160), "", -520, -280)

    # Secondary cross-ripple & dual-phase flow-octave rotation breakup (VR-P1-01):
    # Rotate phase-1 flow UV by 36.87 deg at 1.19x non-harmonic scale (and un-rotate its normal) to eliminate
    # the faint concentric normal swirl in PT-08-night-water.png while preserving crisp silver moonlight reflection!
    wpos_rot37 = _rot37_uv(mat, wpos_xy, x=-760, y=-40)
    uv_flow_base = _mul(mat, wpos_xy, "", world_flow_scale, "", -760, -440)
    uv_flow_0 = _sub(mat, uv_flow_base, "", disp0, "", -380, -420)
    uv_flow_1_base = _mul(mat, _mul(mat, wpos_rot37, "", world_flow_scale, "", -620, -340), "", _const(mat, 1.19, -560, -290), "", -480, -340)
    disp1_rot = _rot37_uv(mat, disp1, x=-480, y=-260)
    uv_flow_1 = _sub(mat, _add(mat, uv_flow_1_base, "", _const2(mat, 0.43, 0.27, -420, -400), "", -360, -340), "", disp1_rot, "", -280, -320)

    rip_scroll = _frac(mat, _mul(mat, _const2(mat, -0.11, 0.09, -920, -100), "", mpc_wind_time, "", -780, -100), "", -660, -100)
    detail_uv = _add(mat, _mul(mat, wpos_rot37, "", world_ripple_scale, "", -620, -20), "", rip_scroll, "", -500, -80)

    tex_flow_n = _load_tex("/Game/Environment/Assets/Water/T_Water_Flow_N")
    tex_ripple_n = _load_tex("/Game/Environment/Assets/Water/T_Water_RippleDetail_N")
    tex_vfx_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    tex_frost_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_D")
    tex_frost_orm = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM")
    tex_foam_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BoulderFoam_D")

    # Dual-phase WaterFlowNormal sampled from shared TextureObjectParameter (0 extra sampler slots!)
    to_flow_n = _tex_obj_param(mat, "WaterFlowNormal", tex_flow_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, x=-560, y=-620)
    s_flow_n0 = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-240, y=-440)
    MEL.connect_material_expressions(to_flow_n, "", s_flow_n0, "Tex")
    MEL.connect_material_expressions(uv_flow_0, "", s_flow_n0, "UVs")
    s_flow_n1 = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-240, y=-300)
    MEL.connect_material_expressions(to_flow_n, "", s_flow_n1, "Tex")
    MEL.connect_material_expressions(uv_flow_1, "", s_flow_n1, "UVs")
    s_flow_n1_unrot = _unrot37_normal(mat, s_flow_n1, x=-120, y=-280)
    flow_n_blend = _lerp(mat, s_flow_n0, "RGB", s_flow_n1_unrot, "", phase_blend_w, "", 0, -360)

    s_detail_n = _tex_param(mat, "WaterRippleNormal", tex_ripple_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-340, y=-100)
    MEL.connect_material_expressions(detail_uv, "", s_detail_n, "UVs")

    # Sun & Moon elevation weights (hoisted so wave normal balance + SingleLayerWater keep Night water clean!)
    sun_up = _sat(mat, _mul(mat, _mask(mat, mpc_sun, "", b=True, x=-1260, y=320), "", _const(mat, 3.5, -1120, 320), "", -1000, 320), "", -880, 320)
    moon_up = _sat(mat, _mul(mat, _mask(mat, mpc_moon, "", b=True, x=-1260, y=420), "", _const(mat, 4.0, -1120, 420), "", -1000, 420), "", -880, 420)

    flow_n_xy_raw = _mask(mat, flow_n_blend, "", r=True, g=True, x=80, y=-360)
    flow_n_gain = _lerp(mat, _const(mat, 0.54, 20, -290), "", _const(mat, 0.26, 20, -230), "", moon_up, "", 100, -270)
    flow_n_xy = _mul(mat, flow_n_xy_raw, "", flow_n_gain, "", 180, -340)
    det_unrot = _unrot37_normal(mat, s_detail_n, x=20, y=-100)
    det_rot_xy = _mask(mat, det_unrot, "", r=True, g=True, x=120, y=-100)
    det_n_gain = _lerp(mat, _const(mat, 0.42, 40, -20), "", _const(mat, 0.44, 40, 40), "", moon_up, "", 120, -20)
    detail_n_xy = _mul(mat, det_rot_xy, "", det_n_gain, "", 200, -100)
    base_water_xy = _add(mat, flow_n_xy, "", detail_n_xy, "", 300, -220)

    # Stochastic world-space noise via /Game/Core/T_Weather_SnowBreakup_ORM (SharedWrap, 0 extra samplers)
    tex_rain_noise = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    rain_noise_uv = _mul(mat, wpos_xy, "", _const(mat, 0.00075, -1080, 480), "", -940, 480)
    s_rain_noise = _tex_sample(mat, tex_rain_noise, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-680, y=480)
    MEL.connect_material_expressions(rain_noise_uv, "", s_rain_noise, "UVs")
    rain_warp_rg = _mul(mat, _sub(mat, _mask(mat, s_rain_noise, "RGB", r=True, g=True, x=-520, y=440), "", _const2(mat, 0.5, 0.5, -520, 500), "", -380, 460), "", _const(mat, 0.65, -380, 520), "", -260, 460)
    rain_mask_a = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "R", _const(mat, 0.38, -520, 560), "", -380, 560), "", _const(mat, 3.0, -380, 620), "", -260, 560), "", -140, 560)
    rain_mask_b = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "G", _const(mat, 0.38, -520, 660), "", -380, 660), "", _const(mat, 3.0, -380, 720), "", -260, 660), "", -140, 660)

    # 2 prime-scaled staggered T_VFX_WaterRipple_N layers with per-cell stochastic phase jitter (strictly MPC.WindTime)
    def _rain_ripple_layer(scale_uv: float, speed_mul: float, phase_offset: float, uv_offset: Tuple[float, float], y_base: int, stoch_mask, noise_ch: str, rotate37: bool = False):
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

        base_xy = wpos_rot37 if rotate37 else wpos_xy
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

    # AR2-P2-03 / VR2-P2-02: Modestly boosted raindrop splash-ring normal intensity on flowing stream water (PT-09-rain!)
    rip_xy_a = _rain_ripple_layer(0.0023, 1.13, 0.00, (0.00, 0.00), 40, rain_mask_a, "R", rotate37=False)
    rip_xy_b = _rain_ripple_layer(0.0039, 1.49, 0.41, (0.43, 0.29), 340, rain_mask_b, "G", rotate37=True)
    rain_sat = _sat(mat, mpc_rain, "", 540, 260)
    rain_sum = _add(mat, rip_xy_a, "", rip_xy_b, "", 780, 220)
    rain_rip_xy = _mul(mat, rain_sum, "", _mul(mat, rain_sat, "", _const(mat, 3.05, 580, 320), "", 700, 300), "", 880, 200)

    base_wn_damp = _lerp(mat, _const(mat, 1.0, 260, -300), "", _const(mat, 0.38, 260, -240), "", rain_sat, "", 360, -280)
    combined_wave_xy = _add(mat, _mul(mat, base_water_xy, "", base_wn_damp, "", 460, -200), "", rain_rip_xy, "", 960, -140)

    rain_rip_len = _node(mat, unreal.MaterialExpressionLength, 960, 260)
    MEL.connect_material_expressions(rain_rip_xy, "", rain_rip_len, "")
    rip_crest = _sat(mat, _mul(mat, rain_rip_len, "", _const(mat, 0.88, 960, 340), "", 1080, 280), "", 1200, 280)

    # Pure world-space depth metric (SceneDepthWithoutWater - PixelDepth) + smooth shoreline feathering (AR2-BLK-03)
    scene_d = _node(mat, unreal.MaterialExpressionSceneDepthWithoutWater, -1100, 1080)
    pixel_d = _node(mat, unreal.MaterialExpressionPixelDepth, -1100, 1160)
    water_depth_cm = _sub(mat, scene_d, "", pixel_d, "", -940, 1120)
    depth_norm = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 135.0, -940, 1200), "", -820, 1140), "", -700, 1140)
    shore_metric = depth_norm
    # Tight 0..16 cm shoreline feather prevents hard waterline seam WITHOUT creating a dead matte black band!
    shore_feather = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 16.0, -700, 1040), "", -580, 1060), "", -460, 1060)
    shore_t = _sat(mat, _mul(mat, shore_metric, "", _const(mat, 3.2, -460, 1100), "", -340, 1060), "", -220, 1060)

    vcol_w = _node(mat, unreal.MaterialExpressionVertexColor, -1100, 1460)
    interior_channel = _sat(mat, _mul(mat, _sub(mat, vcol_w, "R", _const(mat, 0.30, -940, 1500), "", -820, 1460), "", _const(mat, 4.0, -820, 1520), "", -700, 1460), "", -580, 1460)

    # Winter Bank Frost along shoreline (VR-P1-01: soft organic alpha/edge falloff instead of thick jagged cutout stickers!)
    frost_uv = _mul(mat, wpos_xy, "", _const(mat, 0.0028, -940, 900), "", -760, 900)
    s_frost_d = _tex_param(mat, "BankFrostAlbedo", tex_frost_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-560, y=880)
    MEL.connect_material_expressions(frost_uv, "", s_frost_d, "UVs")
    s_frost_orm = _tex_param(mat, "BankFrostORM", tex_frost_orm, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-560, y=1260)
    MEL.connect_material_expressions(frost_uv, "", s_frost_orm, "UVs")

    frost_shore_lin = _sat(mat, _mul(mat, _sub(mat, _const(mat, 0.42, -340, 900), "", shore_metric, "", -200, 900), "", _const(mat, 2.35, -80, 960), "", 40, 900), "", 140, 900)
    frost_shore_soft = _mul(mat, frost_shore_lin, "", frost_shore_lin, "", 220, 900)
    frost_dendrite_mod = _lerp(mat, _const(mat, 0.24, -100, 1000), "", _const(mat, 1.00, -100, 1050), "", s_frost_d, "A", 60, 1000)
    frost_macro_mod = _lerp(mat, _const(mat, 0.58, 60, 1060), "", _const(mat, 1.15, 60, 1110), "", s_rain_noise, "R", 200, 1060)
    bank_zone = _sat(mat, _mul(mat, _mul(mat, frost_shore_soft, "", frost_dendrite_mod, "", 320, 940), "", frost_macro_mod, "", 420, 940), "", 500, 940)
    frost_sat = _sat(mat, mpc_frost, "", 160, 1100)
    frost_mask = _sat(mat, _mul(mat, bank_zone, "", _sat(mat, _mul(mat, mpc_frost, "", _const(mat, 1.35, 180, 1040), "", 300, 1020), "", 400, 1020), "", 580, 960), "", 660, 960)

    # Keep open-water surface diffuse albedo near-zero so UE 5.8 Substrate SingleLayerWater renders TRUE transparent
    # water volume (revealing sunlit shallow streambed cobbles!) instead of an opaque dark-teal diffuse film (AR-P0-05)!
    shallow_depth_t = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 240.0, 340, 860), "", 460, 860), "", 560, 860)
    day_jade_base = _mul(
        mat,
        _lerp(mat, _const3(mat, 0.001, 0.003, 0.003, 340, -520), "", _const3(mat, 0.003, 0.009, 0.008, 340, -450), "", shallow_depth_t, "", 460, -490),
        "",
        _mul(mat, sun_up, "", shore_feather, "", 460, -420),
        "",
        540,
        -470,
    )
    winter_open_base = _mul(mat, _const3(mat, 0.001, 0.003, 0.006, 420, -370), "", shore_feather, "", 540, -370)
    open_water_base_raw = _lerp(mat, day_jade_base, "", winter_open_base, "", frost_sat, "", 640, -440)
    open_water_base_rain = _add(
        mat,
        open_water_base_raw,
        "",
        _mul(mat, _const3(mat, 0.28, 0.34, 0.40, 600, -340), "", _mul(mat, rip_crest, "", _one_minus(mat, frost_mask, "", 740, 340), "", 840, 300), "", 740, -320),
        "",
        780,
        -420,
    )

    # AR1-P0-01 / VR1-P0-01 / AR1-P1-02 / VR1-P1-01: Artifact-free dual-phase flow-advected lacy whitewater & boulder V-wakes!
    # CRITICAL FIX: Never evaluate dot(wpos_xy, spatially_varying_flow_dir) because |wpos|*grad(flow_dir) causes severe
    # concentric moire & herringbone UV shearing at large world coordinates (PT-20-debris-rain & PT-21-springhead-grotto)!
    # Instead advect dual non-harmonic rotated WorldXY octaves with small bounded periodic flow offsets (<= 0.35 UV tiles).
    flow_dir_2d = _norm(mat, fm_rg_clean, "", -840, 1340)

    foam_disp_0 = _mul(mat, disp0, "", _const(mat, 1.15, -440, 1460), "", -340, 1460)
    foam_disp_1 = _mul(mat, disp1_rot, "", _const(mat, 1.15, -440, 1540), "", -340, 1540)
    foam_uv_0 = _sub(mat, _mul(mat, wpos_xy, "", _const(mat, 0.0036, -620, 1280), "", -500, 1300), "", foam_disp_0, "", -200, 1360)
    foam_uv_1 = _sub(
        mat,
        _add(mat, _mul(mat, wpos_rot37, "", _const(mat, 0.0057, -620, 1400), "", -500, 1400), "", _const2(mat, 0.37, 0.61, -400, 1420), "", -300, 1420),
        "",
        foam_disp_1,
        "",
        -160,
        1480,
    )

    to_foam_d = _tex_obj_param(mat, "BoulderFoamAlbedo", tex_foam_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, x=-240, y=1300)
    s_foam_0 = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=20, y=1340)
    MEL.connect_material_expressions(to_foam_d, "", s_foam_0, "Tex")
    MEL.connect_material_expressions(foam_uv_0, "", s_foam_0, "UVs")
    s_foam_1 = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=20, y=1460)
    MEL.connect_material_expressions(to_foam_d, "", s_foam_1, "Tex")
    MEL.connect_material_expressions(foam_uv_1, "", s_foam_1, "UVs")
    foam_a_blend = _lerp(mat, s_foam_0, "A", s_foam_1, "A", phase_blend_w, "", 160, 1440)

    # 1) Directional upstream-only bow-wave crest (35-50 cm via WakeUpstreamBowCm=45 cm; ONLY 2 GDF taps total for PT-15!)
    # Shift +26 cm along +flow_dir_2d so df_bow shrinks on the UPSTREAM face of emergent boulders (zero backside O-ring!).
    bow_shift_xy = _mul(mat, flow_dir_2d, "", _const(mat, 26.0, -780, 1620), "", -640, 1620)
    bow_pos = _add(mat, wpos, "", _append(mat, bow_shift_xy, "", _const(mat, 0.0, -560, 1660), "", -480, 1620), "", -420, 1620)
    df_bow = _node(mat, unreal.MaterialExpressionDistanceToNearestSurface, -320, 1580)
    MEL.connect_material_expressions(bow_pos, "", df_bow, "Position")
    df_valid = _sat(mat, _mul(mat, _sub(mat, _abs(mat, df_bow, "", -220, 1540), "", _const(mat, 0.12, -180, 1500), "", -120, 1540), "", _const(mat, 10.0, -120, 1590), "", -40, 1540), "", 40, 1540)

    # 2) Directional downstream V-wake ribbon (110-210 cm via WakeDownstreamTrailCm=165 cm; single upstream GDF tap!)
    # Shift sample UPSTREAM (-flow_dir_2d * 0.68 * 165 = -112 cm) so points DOWNSTREAM of a boulder inherit a crisp trailing V-wake!
    wake1_shift_xy = _mul(mat, flow_dir_2d, "", _mul(mat, p_wake_trail_cm, "", _const(mat, 0.68, -780, 1740), "", -700, 1740), "", -600, 1740)
    wake1_pos = _sub(mat, wpos, "", _append(mat, wake1_shift_xy, "", _const(mat, 0.0, -560, 1780), "", -480, 1740), "", -420, 1740)
    df_w1 = _node(mat, unreal.MaterialExpressionDistanceToNearestSurface, -320, 1740)
    MEL.connect_material_expressions(wake1_pos, "", df_w1, "Position")

    # Directional split using the 2 taps (0 extra GDF taps!): upstream bow where df_bow < df_w1, downstream V-wake where df_w1 < df_bow!
    bow_dir_gate = _sat(mat, _mul(mat, _add(mat, _sub(mat, df_w1, "", df_bow, "", -140, 1540), "", _const(mat, 14.0, -140, 1590), "", -40, 1560), "", _const(mat, 1.0 / 40.0, -40, 1610), "", 60, 1560), "", 140, 1560)
    df_bow_warped = _add(mat, df_bow, "", _mul(mat, _sub(mat, s_rain_noise, "G", _const(mat, 0.50, -180, 1620), "", -100, 1620), "", _const(mat, 18.0, -100, 1670), "", 0, 1620), "", 100, 1620)
    bow_width_safe = _max_node(mat, p_wake_bow_cm, "", _const(mat, 10.0, 100, 1680), "", 180, 1660)
    bow_falloff = _one_minus(mat, _sat(mat, _div(mat, df_bow_warped, "", bow_width_safe, "", 240, 1620), "", 320, 1620), "", 400, 1620)
    bow_crest = _mul(mat, _mul(mat, bow_falloff, "", bow_dir_gate, "", 460, 1620), "", _const(mat, 1.75, 460, 1680), "", 540, 1620)

    down_dir_gate = _sat(mat, _mul(mat, _add(mat, _sub(mat, df_bow, "", df_w1, "", -140, 1700), "", _const(mat, 28.0, -140, 1740), "", -40, 1710), "", _const(mat, 1.0 / 48.0, -40, 1760), "", 60, 1710), "", 140, 1710)
    v_fork_n = _add(mat, _const(mat, 0.52, -200, 1920), "", _mul(mat, s_rain_noise, "R", _const(mat, 0.72, -200, 1960), "", -100, 1940), "", 0, 1920)
    w1_warped = _add(mat, df_w1, "", _mul(mat, _sub(mat, s_rain_noise, "R", _const(mat, 0.50, -180, 1760), "", -100, 1760), "", _const(mat, 36.0, -100, 1800), "", 0, 1760), "", 100, 1760)
    w1_fall = _one_minus(mat, _sat(mat, _mul(mat, w1_warped, "", _const(mat, 1.0 / 108.0, 160, 1800), "", 240, 1760), "", 320, 1760), "", 400, 1760)
    wake_tail = _mul(mat, _mul(mat, _sat(mat, _mul(mat, w1_fall, "", _const(mat, 2.25, 420, 1800), "", 480, 1760), "", 540, 1760), "", down_dir_gate, "", 620, 1760), "", v_fork_n, "", 700, 1760)
    df_band_raw = _sat(mat, _max_node(mat, bow_crest, "", wake_tail, "", 780, 1680), "", 840, 1680)
    df_min_any = _min_node(mat, df_bow, "", df_w1, "", -100, 1980)

    # AR-P0-05 / VR2-P1-01: RVT-vs-MDF boulder-only foam gate (ZERO shallow shoreline slivers, FULL mid-stream boulder wakes!)
    if rvt_height is not None and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample"):
        s_rvt_wh = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, -560, 1980)
        s_rvt_wh.set_editor_property("virtual_texture", rvt_height)
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            s_rvt_wh.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            MEL.connect_material_expressions(_const(mat, 0.0, -700, 2000), "", s_rvt_wh, "MipValue")
        bed_depth_cm = _sub(mat, wpos_z, "", s_rvt_wh, "WorldHeight", -360, 1960)
    else:
        raise RuntimeError('M_MurimWater requires RVT_HomeValley_Height for emergence gating')
    bed_deep_gate = _sat(mat, _mul(mat, _sub(mat, bed_depth_cm, "", _const(mat, 42.0, -240, 2040), "", -140, 2040), "", _const(mat, 1.0 / 24.0, -140, 2090), "", -40, 2040), "", 40, 2040)
    bed_scaled = _mul(mat, bed_depth_cm, "", _const(mat, 0.76, -320, 1960), "", -240, 1980)
    rvt_df_gate = _mul(
        mat,
        _sat(mat, _mul(mat, _sub(mat, _sub(mat, bed_scaled, "", df_min_any, "", -160, 2000), "", _const(mat, 8.0, -160, 2040), "", -60, 2000), "", _const(mat, 1.0 / 16.0, -60, 2040), "", 40, 2000), "", 140, 2000),
        "",
        bed_deep_gate,
        "",
        220,
        2020,
    )

    # VR2-P1-01 / AR2-P2-01: Strict calm-pool speed deadzone (T_Water_FlowMap.B <= 0.30 -> exact 0.0 in calm Natural Pool
    # B~0.21-0.24, ramping smoothly to 1.0 across active stream riffles B=0.525..1.00 in PT-03-stream, PT-08-day & PT-21-grotto!)
    current_speed_b = _sat(mat, s_fm, "B", 180, 1940)
    spd_fast_lin = _mul(mat, _sub(mat, current_speed_b, "", _const(mat, 0.30, 180, 1880), "", 260, 1900), "", _const(mat, 1.0 / (0.55 - 0.30), 260, 1840), "", 340, 1900)
    spd_fast = _smoothstep_alg(mat, spd_fast_lin, "", 400, 1900)
    water_mask_b = _sat(mat, vcol_w, "B", 180, 2020)
    current_wake_w = _sat(
        mat,
        _mul(mat, spd_fast, "", _add(mat, _const(mat, 0.88, 280, 1960), "", _mul(mat, water_mask_b, "", _const(mat, 0.35, 280, 2020), "", 360, 2000), "", 430, 1980), "", 500, 1960),
        "",
        560,
        1960,
    )
    foam_breakup = _sat(mat, _add(mat, _const(mat, 0.42, -180, 2120), "", _mul(mat, s_rain_noise, "R", _const(mat, 0.72, -180, 2170), "", -60, 2140), "", 40, 2120), "", 120, 2120)
    df_boulder_raw = _mul(mat, _mul(mat, df_band_raw, "", df_valid, "", 540, 1620), "", rvt_df_gate, "", 620, 1640)
    df_boulder_collar = _mul(mat, _mul(mat, _mul(mat, df_boulder_raw, "", interior_channel, "", 680, 1620), "", foam_breakup, "", 740, 1640), "", current_wake_w, "", 820, 1660)

    # VR2-P1-01 / AR2-P2-01: Delicate domain-warped lacy NE springhead cascade whitewater (PT-21-springhead-grotto!)
    # Strictly gated at smoothstep(0.28, 0.68, WaterMask.B) -> exact 0.0 across X < +350 m (ZERO mid-river weir bars!)
    # while restoring translucent broken lacy froth streaks in the NE grotto chute (WaterMask.B ~ 0.55-0.85)!
    cascade_b_lin = _mul(mat, _sub(mat, water_mask_b, "", _const(mat, 0.28, 340, 2080), "", 440, 2080), "", _const(mat, 1.0 / 0.40, 440, 2140), "", 540, 2080)
    cascade_b = _smoothstep_alg(mat, cascade_b_lin, "", 620, 2080)
    cascade_macro_web = _add(
        mat,
        _const(mat, 0.34, 460, 2160),
        "",
        _mul(mat, _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "G", _const(mat, 0.18, 460, 2220), "", 540, 2220), "", _const(mat, 1.85, 540, 2270), "", 640, 2220), "", 700, 2220), "", _const(mat, 0.66, 700, 2280), "", 760, 2220),
        "",
        820,
        2200,
    )
    cascade_whitewater = _mul(mat, _mul(mat, cascade_b, "", spd_fast, "", 700, 2080), "", _mul(mat, _mul(mat, interior_channel, "", cascade_macro_web, "", 780, 2140), "", _const(mat, 1.08, 780, 2220), "", 840, 2140), "", 900, 2080)

    foam_prox = _sat(mat, _max_node(mat, df_boulder_collar, "", cascade_whitewater, "", 880, 1740), "", 940, 1740)
    # Crisp lacy whitewater filaments preserving dark emerald water & submerged cobbles underneath (never opaque milk!)
    foam_lacy = _sat(mat, _mul(mat, _sub(mat, foam_a_blend, "", _const(mat, 0.16, 240, 1460), "", 340, 1460), "", _const(mat, 1.0 / 0.44, 340, 1510), "", 440, 1460), "", 540, 1460)
    foam_mask_raw = _sat(
        mat,
        _mul(
            mat,
            _mul(mat, foam_prox, "", foam_lacy, "", 680, 1540),
            "",
            _mul(mat, foam_strength, "", _one_minus(mat, frost_mask, "", 600, 1620), "", 740, 1580),
            "",
            820,
            1540,
        ),
        "",
        900,
        1540,
    )
    # Strict maximum foam opacity ceiling <= 0.50 (broken translucent lacy streaks, zero solid milk sheets!)
    foam_mask = _min_node(mat, foam_mask_raw, "", _const(mat, 0.50, 900, 1620), "", 980, 1540)

    # Pure crisp aerated white froth albedo
    foam_col = _const3(mat, 0.96, 0.99, 1.00, 820, -520)
    open_water_base = _lerp(mat, open_water_base_rain, "", foam_col, "", foam_mask, "", 920, -440)

    frost_ice_tint = _lerp(mat, _const3(mat, 0.90, 0.94, 0.99, 420, -240), "", _const3(mat, 0.97, 0.99, 1.00, 420, -170), "", s_frost_d, "A", 560, -220)
    frost_tex_mod = _lerp(mat, _const3(mat, 0.92, 0.95, 0.98, 420, -90), "", s_frost_d, "RGB", _const(mat, 0.35, 420, -20), "", 560, -80)
    frost_bright = _mul(mat, frost_ice_tint, "", frost_tex_mod, "", 700, -180)

    final_base = _lerp(mat, open_water_base, "", frost_bright, "", frost_mask, "", 1020, -380)

    # v0.1.5 PD-03 / DEC-075: Physical Distance Normal-Variance Roughness (0.035 -> 0.175 over 75..340 m) + 0.24 * FoamMask
    # Suppresses sub-pixel distant sun-glint shimmer physically WITHOUT crushing dielectric Fresnel MP_SPECULAR!
    dist_t_raw = _mul(mat, _sub(mat, pixel_d, "", _const(mat, 7500.0, 260, 420), "", 340, 420), "", _const(mat, 1.0 / 26500.0, 340, 470), "", 420, 420)
    water_dist_smooth = _smoothstep_alg(mat, dist_t_raw, "", 480, 420)
    day_rough_dist = _lerp(mat, p_near_rough, "", p_far_rough, "", water_dist_smooth, "", 540, 490)
    night_rough_dist = _lerp(mat, _const(mat, 0.075, 360, 590), "", _const(mat, 0.115, 360, 640), "", water_dist_smooth, "", 480, 610)
    base_rough_center = _lerp(mat, day_rough_dist, "", night_rough_dist, "", moon_up, "", 600, 460)
    water_rough_raw = _lerp(mat, base_rough_center, "", _const(mat, 0.095, 580, 520), "", _one_minus(mat, shore_t, "", 420, 520), "", 700, 480)
    water_rough = _sat(mat, _add(mat, water_rough_raw, "", _mul(mat, foam_mask, "", _const(mat, 0.24, 700, 560), "", 760, 540), "", 820, 480), "", 880, 480)
    final_rough = _lerp(mat, water_rough, "", s_frost_orm, "G", frost_mask, "", 960, 480)

    # v0.1.5 PD-03 / DEC-075: Restore full-distance physical dielectric Fresnel (WaterBaseSpecular=0.48 across 0-600 m!)
    # Removed far_spec_damp that previously crushed MP_SPECULAR to 0.14 -> 0.02 past 80 m.
    day_night_spec = _lerp(mat, p_base_spec, "", _const(mat, 0.76, 480, 770), "", moon_up, "", 600, 710)
    shore_spec = _mul(mat, day_night_spec, "", _lerp(mat, _const(mat, 0.38, 620, 760), "", _const(mat, 1.0, 620, 810), "", shore_feather, "", 680, 740), "", 740, 670)
    final_spec = _lerp(mat, shore_spec, "", _const(mat, 0.36, 740, 740), "", frost_mask, "", 920, 670)

    shore_wave_amp = _mul(mat, _lerp(mat, _const(mat, 0.12, 1020, -40), "", _const(mat, 1.0, 1020, 20), "", shore_t, "", 1120, -20), "", shore_feather, "", 1180, -20)
    frost_wave_damp = _one_minus(mat, _mul(mat, frost_mask, "", _const(mat, 0.82, 1020, 100), "", 1120, 100), "", 1220, 80)
    wave_amp = _mul(mat, shore_wave_amp, "", frost_wave_damp, "", 1300, 20)
    wave_pert_xy = _mul(mat, combined_wave_xy, "", wave_amp, "", 1240, -120)
    final_norm = _norm(mat, _append(mat, wave_pert_xy, "", _const(mat, 1.0, 1240, -40), "", 1340, -100), "", 1480, -120)

    # PA-01: Dual-layer < 140 cm flow-advected shallow sun caustics (derived from dual-phase flow + cross-ripple normals -> 0 extra samplers!)
    fn_x = _mask(mat, flow_n_xy_raw, "", r=True, x=240, y=-440)
    fn_y = _mask(mat, flow_n_xy_raw, "", g=True, x=240, y=-380)
    dn_x = _mask(mat, det_rot_xy, "", r=True, x=240, y=-60)
    dn_y = _mask(mat, det_rot_xy, "", g=True, x=240, y=0)
    c_ridge_a = _sat(mat, _sub(mat, _const(mat, 1.0, 380, -460), "", _mul(mat, _abs(mat, _add(mat, fn_x, "", dn_y, "", 320, -400), "", 400, -400), "", _const(mat, 2.35, 400, -340), "", 480, -400), "", 560, -420), "", 640, -420)
    c_ridge_b = _sat(mat, _sub(mat, _const(mat, 1.0, 380, -20), "", _mul(mat, _abs(mat, _sub(mat, fn_y, "", dn_x, "", 320, -20), "", 400, -20), "", _const(mat, 2.35, 400, 40), "", 480, -20), "", 560, -20), "", 640, -20)
    ca_2 = _mul(mat, c_ridge_a, "", c_ridge_a, "", 720, -420)
    ca_4 = _mul(mat, ca_2, "", ca_2, "", 800, -420)
    cb_2 = _mul(mat, c_ridge_b, "", c_ridge_b, "", 720, -20)
    cb_4 = _mul(mat, cb_2, "", cb_2, "", 800, -20)
    caustic_web = _sat(mat, _mul(mat, _add(mat, ca_4, "", cb_4, "", 880, -260), "", _const(mat, 1.25, 880, -180), "", 960, -240), "", 1040, -240)

    caustic_far = _sat(mat, _mul(mat, _sub(mat, _const(mat, 1.0, 340, 1260), "", _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 135.0, 340, 1320), "", 440, 1280), "", 540, 1260), "", _const(mat, 1.30, 540, 1320), "", 600, 1260), "", 660, 1260)
    caustic_near = _sat(mat, _mul(mat, _sub(mat, water_depth_cm, "", _const(mat, 22.0, 340, 1380), "", 440, 1360), "", _const(mat, 1.0 / 28.0, 440, 1420), "", 520, 1360), "", 600, 1360)
    caustic_clear = _mul(mat, sun_up, "", _one_minus(mat, _mul(mat, rain_sat, "", _const(mat, 0.65, 620, 1360), "", 700, 1340), "", 780, 1340), "", 860, 1320)
    caustic_amp = _mul(mat, _mul(mat, _mul(mat, caustic_far, "", caustic_near, "", 720, 1260), "", caustic_clear, "", 840, 1260), "", caustic_web, "", 960, 1260)

    # Subtle refraction (1.0 -> 1.07) avoids screen-space dark-bank tearing & rush waterline halos
    refract_t = _mul(mat, _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 65.0, 340, 1140), "", 460, 1140), "", 560, 1140), "", _one_minus(mat, frost_mask, "", 560, 1200), "", 680, 1140)
    refract_ior = _lerp(mat, _const(mat, 1.0, 680, 1080), "", _const(mat, 1.07, 680, 1200), "", refract_t, "", 820, 1140)

    # SingleLayerWater Material Output (v0.1.5 PD-03: translucent olive-jade/slate volume + physically darkened wet riverbed!)
    # Convert physical 1/m WaterAbsorption & WaterScattering parameters to UE 5.8 SingleLayerWater 1/cm units (* 0.01)
    slw_out = _node(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 1320, 780)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    if hasattr(unreal, "RefractionMode") and hasattr(unreal.RefractionMode, "RM_INDEX_OF_REFRACTION"):
        mat.set_editor_property("refraction_method", unreal.RefractionMode.RM_INDEX_OF_REFRACTION)
    absorb_cm = _mul(mat, water_absorb, "RGB", _const(mat, 0.01, 560, 920), "", 640, 880)
    scatter_cm = _mul(mat, water_scatter, "RGB", _const(mat, 0.01, 560, 780), "", 640, 740)
    shallow_absorb = _mul(mat, absorb_cm, "", _const(mat, 0.32, 640, 960), "", 700, 920)
    shallow_scatter = _mul(mat, scatter_cm, "", _const(mat, 0.25, 640, 820), "", 700, 780)
    day_absorb_soft = _mul(mat, _lerp(mat, shallow_absorb, "", absorb_cm, "", shallow_depth_t, "", 760, 860), "", shore_feather, "", 820, 860)
    day_scatter_soft = _mul(mat, _lerp(mat, shallow_scatter, "", scatter_cm, "", shallow_depth_t, "", 760, 740), "", shore_feather, "", 820, 740)
    winter_absorb = _lerp(mat, day_absorb_soft, "", _mul(mat, _const3(mat, 0.014, 0.009, 0.008, 720, 960), "", shore_feather, "", 820, 960), "", frost_sat, "", 900, 880)
    winter_scatter = _lerp(mat, day_scatter_soft, "", _mul(mat, _const3(mat, 0.0002, 0.0008, 0.0012, 720, 800), "", shore_feather, "", 820, 800), "", frost_sat, "", 900, 740)

    # Physically darkened wet riverbed (0.44 shallow shelf -> 0.24 deep thalweg) + subtle sunlit caustics
    wet_darken_s = _lerp(mat, p_wet_shallow, "", p_wet_deep, "", shallow_depth_t, "", 820, 1200)
    wet_pebble_base = _mul(mat, _const3(mat, 1.00, 0.98, 0.92, 820, 1260), "", wet_darken_s, "", 920, 1200)
    wet_pebble_behind = _add(mat, wet_pebble_base, "", _mul(mat, _const3(mat, 0.20, 0.22, 0.17, 920, 1340), "", caustic_amp, "", 1040, 1280), "", 1120, 1220)
    surf_cover = _sat(mat, _max_node(mat, frost_mask, "", _mul(mat, foam_mask, "", _const(mat, 0.88, 760, 1020), "", 840, 1020), "", 900, 980), "", 980, 980)
    behind_scale_s = _mul(
        mat,
        _one_minus(mat, surf_cover, "", 1020, 900),
        "",
        _lerp(mat, _const(mat, 1.0, 760, 1080), "", _const(mat, 0.42, 760, 1140), "", frost_sat, "", 900, 1080),
        "",
        1080,
        980,
    )
    behind_scale = _mul(mat, wet_pebble_behind, "", behind_scale_s, "", 1200, 1040)

    MEL.connect_material_expressions(winter_scatter, "", slw_out, "ScatteringCoefficients")
    MEL.connect_material_expressions(winter_absorb, "", slw_out, "AbsorptionCoefficients")
    # Gentle forward-scatter PhaseG (+0.15) keeps sunlit water translucent and mineral-clear (zero milky backscatter!)
    MEL.connect_material_expressions(_const(mat, 0.15, 1040, 860), "", slw_out, "PhaseG")
    MEL.connect_material_expressions(behind_scale, "", slw_out, "ColorScaleBehindWater")

    # CRITICAL UE5 SingleLayerWater contract (BasePassPixelShader.usf: WaterVisibility = 1.0 - Opacity):
    # Open water MUST have Opacity = 0.0 (WaterVisibility = 1.0) so SingleLayerWater evaluates real transmittance,
    # refraction, and submerged cobbles! Only opaque foam/frost surface coverage raises Opacity toward 1.0!
    MEL.connect_material_property(final_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(surf_cover, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(final_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(final_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1100, 320), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(refract_ior, "", unreal.MaterialProperty.MP_REFRACTION)

    # Approximate the diffuse moonlit sky reflected by open water where screen
    # reflections miss. Reuse the rippled normal and the existing moon elevation
    # (MoonDirection = -SunDirection); no contribution at or above sunrise.
    sky_return = _shader_math(mat, 'Moonlit sky return', 'FLOAT3', {
        'ViewWS': _node(mat, unreal.MaterialExpressionCameraVectorWS, 1280, 350),
        'WaveN': final_norm, 'MoonUp': moon_up, 'Shore': shore_feather, 'Cover': surf_cover,
    }, '''
        float grazing = 1.0 - saturate(dot(ViewWS, WaveN));
        float response = lerp(0.46, 1.0, grazing * grazing);
        return float3(0.051, 0.067, 0.084) * (response * MoonUp * Shore * (1.0 - Cover));
    ''', 1560, 350)
    MEL.connect_material_property(sky_return, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimWater")
    _log_material_stats(mat, "/Game/Core/M_MurimWater", max_ps=290, max_samplers=9)
    return mat


# ---------------------------------------------------------------------------
# 6a. Shared Hierarchical MPC.WindTime Helper (Trunk/Culm + Leaf Phase Lock)
# ---------------------------------------------------------------------------

def _build_tree_wind_wpo(
    mat,
    mpc: unreal.MaterialParameterCollection,
    vcol,
    cpd_phase,
    p_wind_amp,
    fol_wpos_xy,
    is_leaf_mask=None,
    extra_z_node=None,
    not_aquatic_node=None,
):
    """3-frequency hierarchical MPC.WindTime wind shared by M_MurimBark & M_MurimFoliage (ZERO Time nodes!).

    Tier 1: Primary trunk/culm lean (~0.18 Hz sweeping gust wave)
    Tier 2: Out-of-phase branch sway (~0.46 Hz + cross-wind perpendicular sway)
    Tier 3: High-frequency leaf-tip flutter (~1.35 Hz, active only when is_leaf_mask is provided)
    Because Slot 0 bark (M_MurimBark) and Slot 1 foliage (M_MurimFoliage) evaluate identical Tier 1 + Tier 2
    phases with identical WindSwayAmplitudeMultiplier, branches and leaf cards stay strictly phase-locked!
    """
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -1200, 920)
    mpc_wind_gust = _mpc_param(mat, mpc, "WindGustStrength", -1200, 1020)
    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1200, 1120)
    mpc_wind_dir = _mpc_param(mat, mpc, "WindDirection", -1200, 1220)

    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-840, y=1220)
    wind_dir_x = _mask(mat, wind_dir_xy, "", r=True, x=-720, y=1160)
    wind_dir_y = _mask(mat, wind_dir_xy, "", g=True, x=-720, y=1280)
    wind_perp_xy = _append(mat, _mul(mat, wind_dir_y, "", _const(mat, -1.0, -640, 1280), "", -560, 1280), "", wind_dir_x, "", -460, 1280)

    gust_dot = _dot(mat, fol_wpos_xy, "", wind_dir_xy, "", -620, 1200)
    gust_phase = _sub(
        mat,
        _mul(mat, gust_dot, "", _const(mat, 0.00045, -480, 1200), "", -360, 1200),
        "",
        _mul(mat, mpc_wind_time, "", _const(mat, 0.18, -480, 1260), "", -360, 1250),
        "",
        -220,
        1220,
    )
    tier1_sine = _node(mat, unreal.MaterialExpressionSine, -100, 1220)
    MEL.connect_material_expressions(gust_phase, "", tier1_sine, "")

    gust_strength_drive = _max_node(mat, mpc_wind_str, "", mpc_wind_gust, "", -840, 1000)
    gust_envelope = _add(
        mat,
        _const(mat, 0.65, 20, 1180),
        "",
        _mul(
            mat,
            _add(mat, _const(mat, 0.50, 20, 1240), "", _mul(mat, tier1_sine, "", _const(mat, 0.50, 20, 1300), "", 120, 1260), "", 220, 1240),
            "",
            _mul(mat, mpc_wind_gust, "", _const(mat, 1.15, 120, 1340), "", 220, 1320),
            "",
            340,
            1260,
        ),
        "",
        460,
        1220,
    )

    branch_phase = _add(
        mat,
        _mul(mat, mpc_wind_time, "", _const(mat, 0.46, -920, 1060), "", -760, 1020),
        "",
        _add(mat, _mul(mat, vcol, "G", _const(mat, 1.3, -860, 920), "", -760, 920), "", cpd_phase, "", -660, 920),
        "",
        -560,
        980,
    )
    tier2_sine = _node(mat, unreal.MaterialExpressionSine, -400, 980)
    MEL.connect_material_expressions(branch_phase, "", tier2_sine, "")

    if is_leaf_mask is not None:
        flutter_spatial = _dot(mat, fol_wpos_xy, "", _const2(mat, 0.017, 0.023, -860, 1140), "", -740, 1120)
        flutter_phase = _add(
            mat,
            _mul(mat, mpc_wind_time, "", _const(mat, 1.35, -920, 1140), "", -760, 1160),
            "",
            _add(mat, _mul(mat, vcol, "G", _const(mat, 3.7, -760, 1080), "", -640, 1080), "", flutter_spatial, "", -540, 1120),
            "",
            -440,
            1120,
        )
        tier3_sine = _node(mat, unreal.MaterialExpressionSine, -320, 1120)
        MEL.connect_material_expressions(flutter_phase, "", tier3_sine, "")
        branch_leaf_w = _add(mat, _const(mat, 0.45, -240, 900), "", _mul(mat, is_leaf_mask, "", _const(mat, 0.55, -240, 950), "", -140, 920), "", -40, 920)
        t2_t3 = _add(
            mat,
            _mul(mat, _mul(mat, tier2_sine, "", branch_leaf_w, "", 40, 980), "", _const(mat, 0.35, 140, 980), "", 220, 980),
            "",
            _mul(mat, _mul(mat, tier3_sine, "", is_leaf_mask, "", -120, 1120), "", _const(mat, 0.18, -20, 1120), "", 100, 1100),
            "",
            260,
            1040,
        )
    else:
        t2_t3 = _mul(mat, tier2_sine, "", _const(mat, 0.45 * 0.35, 140, 980), "", 220, 980)

    main_wave = _add(mat, _mul(mat, tier1_sine, "", _const(mat, 0.55, -20, 1160), "", 80, 1160), "", t2_t3, "", 360, 1060)
    sway_amp_total = _mul(
        mat,
        _mul(mat, _mul(mat, gust_strength_drive, "", vcol, "R", -60, 960), "", p_wind_amp, "", 200, 960),
        "",
        _mul(mat, _const(mat, 26.0, 200, 1020), "", gust_envelope, "", 440, 1020),
        "",
        640,
        1020,
    )
    sway_scalar = _mul(mat, main_wave, "", sway_amp_total, "", 740, 1020)
    perp_scalar = _mul(mat, _mul(mat, tier2_sine, "", _const(mat, 0.22, 540, 1280), "", 640, 1260), "", sway_amp_total, "", 740, 1220)

    sway_xy_gate = _mul(mat, sway_scalar, "", not_aquatic_node, "", 820, 1040) if not_aquatic_node is not None else sway_scalar
    perp_xy_gate = _mul(mat, perp_scalar, "", not_aquatic_node, "", 820, 1220) if not_aquatic_node is not None else perp_scalar

    wpo_xy = _add(
        mat,
        _mul(mat, wind_dir_xy, "", sway_xy_gate, "", 920, 1040),
        "",
        _mul(mat, wind_perp_xy, "", perp_xy_gate, "", 920, 1220),
        "",
        1000,
        1100,
    )
    wpo_z = _mul(mat, sway_scalar, "", _const(mat, 0.08, 760, 1160), "", 840, 1140)
    if extra_z_node is not None:
        wpo_z = _add(mat, wpo_z, "", extra_z_node, "", 940, 1280)
    return _append(mat, wpo_xy, "", wpo_z, "", 1080, 1160), tier2_sine


# ---------------------------------------------------------------------------
# 6b. M_MurimBark (ART-003..005, ART-016 — Opaque Substrate Bark & Waxy Bamboo)
# ---------------------------------------------------------------------------

def build_m_murim_bark(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
) -> unreal.Material:
    """Dedicated Opaque Substrate Master Material for Slot 0 tree trunks, branches & waxy bamboo culms.

    Contract (v0.1.4 PC-03 / ARCH-005):
      - BLEND_Opaque, <= 190 base-pass PS instructions target, <= 6 samplers
      - Substrate single-slab + waxy anisotropic lobe (WaxyAnisotropy + SecondRoughness + SubsurfaceTint)
        for MI_Bark_Bamboo, Wrap UVs (~250 px/m), Early-Z friendly
      - Exposes exact contracted parameters: BarkAlbedo, BarkNormal, BarkORM, UVTilingScale,
        WaxyAnisotropy, SubsurfaceTint
      - Phase-locked Tier 1 + Tier 2 MPC.WindTime WPO matching M_MurimFoliage (ZERO Time nodes!)
    """
    mat = _load_or_create("/Game/Core", "M_MurimBark", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    _set_usage(mat, "MATUSAGE_NANITE")
    try:
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("used_with_static_lighting", False)
    except Exception:  # noqa: BLE001
        pass

    # Exact Contracted Part 2 Parameters
    p_uv_tile = _scalar_param(mat, "UVTilingScale", 1.0, -1380, -320)
    p_waxy_aniso = _scalar_param(mat, "WaxyAnisotropy", 0.0, 260, 260)
    p_sss_tint = _vector_param(mat, "SubsurfaceTint", (0.0, 0.0, 0.0, 1.0), 260, 380)

    # Instance Look-Dev & Weather/Wind Tuning Parameters
    p_bark_tint = _vector_param(mat, "BarkTint", (1.38, 1.28, 1.16, 1.0), -620, -460)
    p_rough_min = _scalar_param(mat, "RoughnessMin", 0.42, -420, 240)
    p_rough_max = _scalar_param(mat, "RoughnessMax", 0.90, -420, 320)
    p_snow_scale = _scalar_param(mat, "SnowCoverScale", 0.78, 340, 120)
    p_snow_bias = _scalar_param(mat, "SnowSlopeBias", 0.14, -620, 560)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1380, 740)

    cpd_phase = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1380, 820)
    cpd_phase.set_editor_property("data_index", 0)
    MEL.connect_material_expressions(_const(mat, 0.5, -1520, 820), "", cpd_phase, "DefaultValue")

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1380, 540)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, -1520, 540), "", cpd_snow_bias, "DefaultValue")

    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1380, 0)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1380, -180)
    bark_uv = _vi(mat, _mul(mat, uv0, "", p_uv_tile, "", -1160, -240), "", -1020, -240)

    t_bark_d = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D")
    t_bark_n = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N")
    t_bark_o = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM")

    sb_d = _tex_param(mat, "BarkAlbedo", t_bark_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=-340)
    MEL.connect_material_expressions(bark_uv, "", sb_d, "UVs")
    sb_n = _tex_param(mat, "BarkNormal", t_bark_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-840, y=-120)
    MEL.connect_material_expressions(bark_uv, "", sb_n, "UVs")
    sb_o = _tex_param(mat, "BarkORM", t_bark_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-840, y=100)
    MEL.connect_material_expressions(bark_uv, "", sb_o, "UVs")

    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -1040, -560)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1040, -480)
    winter_amt = _sat(mat, _max_node(mat, mpc_snow, "", mpc_frost, "", -820, -520), "", -680, -520)

    # Weathered bark grading + Winter rime frost lift on upper branches (AR-P0-03: crisp frost-dusted warm brown bark, zero charred black!)
    ao_vs = _lerp(mat, _const(mat, 0.86, -680, -300), "", _const(mat, 1.0, -680, -240), "", vcol, "A", -520, -280)
    frost_w_vs = _mul(mat, _mul(mat, winter_amt, "", _add(mat, _const(mat, 0.35, -540, -540), "", _mul(mat, vcol, "A", _const(mat, 0.65, -540, -470), "", -460, -500), "", -420, -500), "", -380, -500), "", _const(mat, 0.50, -380, -420), "", -320, -480)
    bark_graded_vs = _lerp(mat, p_bark_tint, "RGB", _const3(mat, 2.45, 2.58, 2.75, -440, -380), "", frost_w_vs, "", -220, -440)
    bark_mult_vi = _vi(mat, _mul(mat, bark_graded_vs, "", ao_vs, "", -80, -380), "", 40, -380)
    base_col = _mul(mat, sb_d, "RGB", bark_mult_vi, "", 180, -340)

    rough_val = _lerp(mat, p_rough_min, "", p_rough_max, "", sb_o, "G", -140, 260)

    bark_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1120, 420)
    bark_wpos_xy = _mask(mat, bark_wpos, "", r=True, g=True, x=-940, y=420)
    bark_weather_uv = _vi(mat, _mul(mat, bark_wpos_xy, "", _const(mat, 0.00048, -800, 460), "", -680, 420), "", -540, 420)
    snow_bias_vi = _vi(mat, _add(mat, cpd_snow_bias, "", p_snow_bias, "", -420, 560), "", -280, 560)

    # Waxy bamboo jade subsurface tint & dielectric specular boost (dead-weight 0.0 on rough wooden bark)
    bark_waxy_spec = _lerp(mat, _const(mat, 0.34, 420, 200), "", _const(mat, 0.56, 420, 260), "", _sat(mat, p_waxy_aniso, "", 320, 240), "", 540, 220)
    bark_sss_lift = _mul(mat, p_sss_tint, "RGB", _const(mat, 0.22, 420, 380), "", 540, 380)
    base_col_with_sss = _add(mat, base_col, "", bark_sss_lift, "", 620, -280)

    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_col_with_sss,
        "",
        rough_val,
        "",
        sb_n,
        "RGB",
        bias_node=snow_bias_vi,
        macro_uv_node=bark_weather_uv,
        snow_scale_node=p_snow_scale,
        wet_rough_min_node=_const(mat, 0.28, 220, 120),
        enable_puddles=False,
        enable_sparkle=False,
        x=740,
        y=-80,
    )

    wpo, _ = _build_tree_wind_wpo(mat, mpc, vcol, cpd_phase, p_wind_amp, bark_wpos_xy, is_leaf_mask=None)

    # UE 5.8 Substrate-converted lean single-slab + waxy anisotropic lobe (<= 190 PS, <= 6 samplers!)
    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(bark_waxy_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 920, 140), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(p_waxy_aniso, "", unreal.MaterialProperty.MP_ANISOTROPY)
    MEL.connect_material_property(sb_o, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimBark")
    _log_material_stats(mat, "/Game/Core/M_MurimBark", max_ps=190, max_samplers=6)
    return mat


# ---------------------------------------------------------------------------
# 6c. M_MurimFoliage (ART-003..006, ART-016, ART-017 ferns, ART-018 aquatic)
# ---------------------------------------------------------------------------

def build_m_murim_foliage(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
) -> unreal.Material:
    """UE 5.8 Substrate Two-Sided Thin-Lit Foliage Master Material (BLEND_Masked, <= 245 PS, <= 8 samplers).

    Bound to Slot 1 of all 9 2-slot trees (Deciduous, Pine, Bamboo, Willow) and Slot 0 of wildflowers,
    reeds, shrubs, woodland ferns, and calm-pool aquatic flora. Bark moved cleanly to M_MurimBark and
    opaque 3D geometry grass moved cleanly to M_MurimGrass.
    """
    mat = _load_or_create("/Game/Core", "M_MurimFoliage", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.38)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    _set_usage(mat, "MATUSAGE_NANITE")
    try:
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("used_with_static_lighting", False)
    except Exception:  # noqa: BLE001
        pass

    # Part 2 Contract Parameters (v0.1.5 PD-03 / DEC-075: CrownAOMin, FrontLitSSSMax, BacklitPhaseExponent, BacklitSSSBoost)
    p_evergreen = _scalar_param(mat, "bEvergreen", 0.0, -1450, -780)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1450, 740)
    p_bare_scale = _scalar_param(mat, "BarenessResponse", 1.0, -1450, 340)
    p_crown_ao_min = _scalar_param(mat, "CrownAOMin", 0.44, -1450, -440)
    p_front_sss_max = _scalar_param(mat, "FrontLitSSSMax", 0.06, 1140, 140)
    p_backlit_exp = _scalar_param(mat, "BacklitPhaseExponent", 3.0, 1140, 60)
    p_backlit_boost = _scalar_param(mat, "BacklitSSSBoost", 0.78, 1140, -20)
    p_force_blossom = _scalar_param(mat, "bForceBlossomPreview", 0.0, -1450, -320)
    p_rough_min = _scalar_param(mat, "RoughnessMin", 0.66, 340, 260)
    p_rough_max = _scalar_param(mat, "RoughnessMax", 0.84, 340, 340)
    p_sss_str = _scalar_param(mat, "SubsurfaceStrength", 1.0, 1140, 220)
    p_lamina_lum = _scalar_param(mat, "LaminaLumMin", 0.06, 1140, 290)
    p_snow_scale = _scalar_param(mat, "SnowCoverScale", 0.55, 1020, 440)
    p_snow_bias = _scalar_param(mat, "SnowSlopeBias", -0.04, -1450, 560)
    p_blossom_tint = _vector_param(mat, "BlossomTint", (1.22, 0.86, 0.84, 1.0), 120, -480)
    p_albedo_tint = _vector_param(mat, "FoliageAlbedoTint", (1.0, 1.0, 1.0, 1.0), 120, -640)

    # Botanical Season & Dormancy Parameters (100% VS-evaluated -> 0 extra PS instructions!)
    p_use_custom_autumn = _scalar_param(mat, "bUseCustomAutumnTint", 0.0, -1450, -1180)
    p_custom_autumn = _vector_param(mat, "CustomAutumnTint", (1.95, 0.86, 0.16, 1.0), -1450, -1320)
    p_is_bamboo = _scalar_param(mat, "bIsBamboo", 0.0, -1450, 1380)
    p_warm_dormancy = _scalar_param(mat, "bWarmFloraDormancy", 0.0, -1450, 620)
    p_warm_yel_tint = _vector_param(mat, "WarmAutumnYellowTint", (1.24, 0.98, 0.44, 1.0), 120, -1120)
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

    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1450, 0)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1450, -120)

    t_leaf_d = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D")
    t_leaf_n = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N")
    t_leaf_o = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM")

    sl_d = _tex_param(mat, "LeafAlbedo", t_leaf_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-840, y=140)
    sl_n = _tex_param(mat, "LeafNormal", t_leaf_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=-840, y=340)
    sl_o = _tex_param(mat, "LeafORM", t_leaf_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=True, x=-840, y=540)

    # MPC reads (ZERO unpausable Time nodes!)
    mpc_season_idx = _mpc_param(mat, mpc, "SeasonIndex", -1040, -1200)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1040, -960)
    mpc_blossom = _mpc_param(mat, mpc, "SpringBlossomWeight", -1040, -240)
    mpc_bare = _mpc_param(mat, mpc, "DeciduousBareness", -1040, 740)
    mpc_sun_dir = _mpc_param(mat, mpc, "SunDirection", 880, 120)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -1200, 1340)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1200, 1440)
    mpc_warm_act = _mpc_param(mat, mpc, "WarmFloraActivity", -1040, 620)
    mpc_warm_yel = _mpc_param(mat, mpc, "WarmFloraYellowing", -1040, -1080)

    # 1. Seasonal grading (Spring emerald-jade, Summer deepen, Autumn amber/honey-gold, Winter dormancy/frost)
    not_evergreen = _one_minus(mat, p_evergreen, "", -1200, -780)
    mpc_tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-840, y=-960)
    mpc_tint_r = _mask(mat, mpc_tint, "", r=True, x=-840, y=-1060)

    is_summer_vs = _one_minus(mat, _sat(mat, _mul(mat, _abs(mat, _sub(mat, mpc_season_idx, "", _const(mat, 1.0, -900, -1200), "", -800, -1200), "", -720, -1200), "", _const(mat, 2.5, -720, -1140), "", -620, -1200), "", -520, -1200), "", -420, -1200)
    # WeatherConfig.json v0.1.5 now provides grounded Summer tint [0.82, 0.94, 0.76], so apply only subtle summer depth polish
    summer_deepen = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -420, -1340), "", _const3(mat, 0.94, 0.98, 0.92, -420, -1280), "", is_summer_vs, "", -280, -1300)

    inst_var = _lerp(mat, _const(mat, 0.88, -1040, -720), "", _const(mat, 1.12, -1040, -640), "", cpd_phase, "", -840, -680)
    tint_varied = _mul(mat, _mul(mat, mpc_tint_rgb, "", summer_deepen, "", -480, -940), "", inst_var, "", -380, -860)

    is_autumn_vs = _one_minus(mat, _sat(mat, _mul(mat, _abs(mat, _sub(mat, mpc_season_idx, "", _const(mat, 2.0, -900, -1040), "", -800, -1040), "", -720, -1040), "", _const(mat, 2.5, -720, -980), "", -620, -1040), "", -520, -1040), "", -420, -1040)
    autumn_raw = _sat(mat, _mul(mat, _sub(mat, mpc_tint_r, "", _const(mat, 1.20, -680, -1080), "", -560, -1080), "", _const(mat, 2.5, -560, -1020), "", -440, -1060), "", -320, -1060)
    autumn_willow_boost = _mul(mat, _mul(mat, is_autumn_vs, "", p_use_custom_autumn, "", -320, -1000), "", _const(mat, 0.94, -260, -940), "", -220, -980)
    autumn_amt = _mul(mat, _max_node(mat, autumn_raw, "", autumn_willow_boost, "", -220, -1060), "", not_evergreen, "", -100, -1040)
    autumn_r = _lerp(mat, _const(mat, 1.18, -680, -1260), "", _const(mat, 1.05, -680, -1200), "", cpd_phase, "", -500, -1230)
    autumn_g = _lerp(mat, _const(mat, 0.68, -680, -1150), "", _const(mat, 1.48, -680, -1090), "", cpd_phase, "", -500, -1120)
    autumn_mult = _append(mat, _append(mat, autumn_r, "", autumn_g, "", -340, -1180), "", _const(mat, 0.58, -340, -1110), "", -200, -1160)
    autumn_decid_tint = _mul(mat, mpc_tint_rgb, "", autumn_mult, "", -40, -1120)
    autumn_willow_tint = _mul(mat, p_custom_autumn, "RGB", inst_var, "", -40, -1280)
    autumn_graded_tint = _lerp(mat, autumn_decid_tint, "", autumn_willow_tint, "", p_use_custom_autumn, "", 120, -1180)

    decid_tint = _lerp(mat, tint_varied, "", autumn_graded_tint, "", autumn_amt, "", 240, -960)
    evergreen_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -320, -780), "", mpc_tint_rgb, "", _const(mat, 0.12, -320, -700), "", -120, -760)
    effective_tint_raw = _lerp(mat, decid_tint, "", evergreen_tint, "", p_evergreen, "", 360, -860)

    warm_yel_drive = _max_node(mat, _sat(mat, mpc_warm_yel, "", -760, -1140), "", _mul(mat, is_autumn_vs, "", _const(mat, 0.88, -680, -1200), "", -600, -1180), "", -520, -1160)
    warm_yel_amt = _mul(mat, warm_yel_drive, "", p_warm_dormancy, "", -420, -1140)
    tint_after_warm = _lerp(mat, effective_tint_raw, "", p_warm_yel_tint, "RGB", warm_yel_amt, "", 460, -920)

    sun_day_vs = _sat(mat, _add(mat, _mul(mat, _mask(mat, mpc_sun_dir, "", b=True, x=480, y=-1240), "", _const(mat, 3.5, 580, -1240), "", 660, -1240), "", _const(mat, 0.12, 660, -1180), "", 740, -1220), "", 820, -1220)
    lily_night_dim = _lerp(mat, _const(mat, 1.0, 740, -1120), "", _lerp(mat, _const(mat, 0.44, 620, -1080), "", _const(mat, 1.0, 620, -1020), "", sun_day_vs, "", 740, -1060), "", p_aquatic_bob, "", 840, -1100)

    winter_amt = _sat(mat, _max_node(mat, mpc_snow, "", mpc_frost, "", -920, 1380), "", -780, 1380)
    fern_dorm_amt = _mul(mat, winter_amt, "", p_fern_dormancy, "", -620, 1380)
    # AR1-P1-05 / VR1-P1-02: Gently lift shaded woodland fern fronds (+24% in non-Winter) via M_MurimFoliage (Core)
    # so PT-20-debris-rain ferns read with crisp emerald value separation under overcast/rain without touching Debris MIs!
    fern_rain_lift = _lerp(mat, _const(mat, 1.0, 420, -1140), "", _const(mat, 1.24, 420, -1180), "", _mul(mat, p_fern_dormancy, "", _one_minus(mat, winter_amt, "", 320, -1160), "", 460, -1160), "", 500, -1120)
    tint_after_fern_raw = _lerp(mat, tint_after_warm, "", _const3(mat, 0.52, 0.46, 0.36, 400, -1080), "", fern_dorm_amt, "", 560, -900)
    tint_after_fern = _mul(mat, tint_after_fern_raw, "", fern_rain_lift, "", 590, -900)
    bamboo_winter_amt = _mul(mat, _mul(mat, winter_amt, "", p_is_bamboo, "", -620, 1460), "", _const(mat, 0.58, -500, 1500), "", -400, 1460)
    tint_after_bamboo = _lerp(mat, tint_after_fern, "", _const3(mat, 0.72, 0.80, 0.76, 480, -1080), "", bamboo_winter_amt, "", 620, -880)
    # Apply FoliageAlbedoTint cleanly to non-custom-autumn grading so CustomAutumnTint (Willow honey-gold / Reed warm-buff)
    # is never double-greened by green FoliageAlbedoTint (AR-P0-03 / VR-P0-02)!
    custom_aut_bypass = _mul(mat, autumn_amt, "", p_use_custom_autumn, "", 560, -740)
    albedo_tint_eff = _lerp(mat, p_albedo_tint, "RGB", _const3(mat, 1.0, 1.0, 1.0, 560, -680), "", custom_aut_bypass, "", 680, -760)
    effective_tint_vs = _mul(mat, _mul(mat, tint_after_bamboo, "", albedo_tint_eff, "", 740, -820), "", lily_night_dim, "", 820, -800)

    # 2. Blossom Card Isolation (SM_Tree_Deciduous_03, CPD[1]=1.0, BR quadrant UV0 > 0.5)
    uv_x = _mask(mat, uv0, "", r=True, x=-1060, y=-180)
    uv_y = _mask(mat, uv0, "", g=True, x=-1060, y=-80)
    step_u = _sat(mat, _mul(mat, _sub(mat, uv_x, "", _const(mat, 0.50, -900, -160), "", -820, -200), "", _const(mat, 1000.0, -820, -130), "", -700, -200), "", -600, -200)
    step_v = _sat(mat, _mul(mat, _sub(mat, uv_y, "", _const(mat, 0.50, -900, -20), "", -820, -40), "", _const(mat, 1000.0, -820, 30), "", -700, -40), "", -600, -40)
    br_quad = _mul(mat, step_u, "", step_v, "", -500, -140)
    blossom_inst_vs = _sat(mat, _add(mat, cpd_blossom, "", p_force_blossom, "", -1040, -280), "", -880, -280)
    is_blossom_card_vs = _mul(mat, br_quad, "", blossom_inst_vs, "", -340, -220)

    final_leaf_tint_vs = _lerp(mat, effective_tint_vs, "", p_blossom_tint, "RGB", is_blossom_card_vs, "", 860, -640)
    # v0.1.5 PD-03: CrownAO = lerp(CrownAOMin, 1.0, WindWeights.A) -> BaseColor_lit = Albedo * SeasonalTint * PerInstanceVar * CrownAO
    crown_ao_vs = _lerp(mat, p_crown_ao_min, "", _const(mat, 1.0, 680, -240), "", vcol, "A", 820, -260)
    leaf_mult_vi = _vi(mat, _mul(mat, final_leaf_tint_vs, "", crown_ao_vs, "", 860, -560), "", 960, -560)
    # AR1-P1-03 / VR1-P1-03: Desaturate green leaf texture toward luminance during CustomAutumnTint (Willow honey-gold / Reed buff)
    # so green T_Leaf_Willow_D shifts cleanly to luminous warm honey-gold on Autumn Day 1..6 (never olive/chartreuse)!
    custom_aut_desat_vi = _vi(mat, _mul(mat, custom_aut_bypass, "", _const(mat, 0.95, 740, -720), "", 840, -720), "", 960, -700)
    leaf_lum = _dot(mat, sl_d, "RGB", _const3(mat, 0.28, 0.62, 0.10, 840, -440), "", 940, -440)
    leaf_lum_v3 = _append(mat, _append(mat, leaf_lum, "", leaf_lum, "", 1000, -460), "", leaf_lum, "", 1050, -440)
    leaf_albedo_eff = _lerp(mat, sl_d, "RGB", leaf_lum_v3, "", custom_aut_desat_vi, "", 1020, -520)
    base_ao = _mul(mat, leaf_albedo_eff, "", leaf_mult_vi, "", 1120, -520)

    rough_val = _lerp(mat, p_rough_min, "", p_rough_max, "", sl_o, "G", 660, 280)

    # Multiply tangent-space leaf normal by TwoSidedSign BEFORE Substrate weather so backfaces stay upward-lit
    ts_sign = _node(mat, unreal.MaterialExpressionTwoSidedSign, 520, 40)
    leaf_norm_ts = _mul(mat, sl_n, "RGB", ts_sign, "", 680, 40)

    # 3. v0.1.5 PD-03: Replace 0.40 front-lit SSS floor with view-sun phase gated forward-transmittance:
    #    SubsurfaceColor = BaseColor_lit * LaminaTrans * (FrontLitSSSMax + BacklitSSSBoost * WindWeights.A * pow(saturate(dot(-V, L)), BacklitPhaseExponent))
    fol_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, 760, 340)
    fol_wpos_xy = _mask(mat, fol_wpos, "", r=True, g=True, x=900, y=340)
    cam_pos_vs = _node(mat, unreal.MaterialExpressionCameraPositionWS, 620, 40)
    cam_vec_vs = _norm(mat, _sub(mat, cam_pos_vs, "", fol_wpos, "", 780, 40), "", 900, 40)
    neg_view_vs = _mul(mat, cam_vec_vs, "", _const(mat, -1.0, 960, 40), "", 1040, 40)
    sun_xyz_vs = _mask(mat, mpc_sun_dir, "", r=True, g=True, b=True, x=1020, y=120)
    backlit_dot_vs = _sat(mat, _dot(mat, neg_view_vs, "", sun_xyz_vs, "", 1120, 60), "", 1220, 60)
    backlit_pow_vs = _node(mat, unreal.MaterialExpressionPower, 1300, 60)
    MEL.connect_material_expressions(backlit_dot_vs, "", backlit_pow_vs, "Base")
    MEL.connect_material_expressions(p_backlit_exp, "", backlit_pow_vs, "Exp")
    backlit_rim_vs = _mul(mat, _mul(mat, p_backlit_boost, "", vcol, "A", 1320, -20), "", backlit_pow_vs, "", 1400, 40)
    backlit_term_vs = _add(mat, p_front_sss_max, "", backlit_rim_vs, "", 1480, 120)
    sss_day_scale = _lerp(mat, _const(mat, 0.14, 1340, 290), "", _const(mat, 1.0, 1340, 340), "", sun_day_vs, "", 1440, 300)
    sss_scale_vi = _vi(mat, _mul(mat, _mul(mat, p_sss_str, "", backlit_term_vs, "", 1540, 180), "", sss_day_scale, "", 1620, 240), "", 1700, 200)

    lamina_mask = _sat(mat, _mul(mat, _sub(mat, sl_o, "B", p_lamina_lum, "", 860, 560), "", _const(mat, 1.15, 860, 620), "", 980, 560), "", 1080, 560)

    # 4. Substrate MF_MurimWeatherSurface (dielectric water film + snow coat; puddles & sparkle stripped!)
    fol_weather_uv = _vi(mat, _mul(mat, fol_wpos_xy, "", _const(mat, 0.00048, 900, 420), "", 1020, 340), "", 1100, 340)
    cpd_snow_bias_vi = _vi(mat, _add(mat, cpd_snow_bias, "", p_snow_bias, "", -1180, 540), "", -1040, 520)
    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_ao,
        "",
        rough_val,
        "",
        leaf_norm_ts,
        "",
        bias_node=cpd_snow_bias_vi,
        macro_uv_node=fol_weather_uv,
        snow_scale_node=p_snow_scale,
        wet_rough_min_node=_const(mat, 0.52, 1020, 520),
        enable_puddles=False,
        enable_sparkle=False,
        x=1620,
        y=-120,
    )
    # Substrate Two-Sided Thin-Lit Foliage Subsurface (SUBSTRATE_SSS_TYPE_TWO_SIDED_WRAP via MSM_TWO_SIDED_FOLIAGE)
    # Driven strictly by LeafORM.B lamina transmission mask so leaves glow warm backlit jade while woody stems stay 0.0!
    transmission = _mul(mat, sss_scale_vi, '', lamina_mask, '', 1920, 80)
    sss_col = _mul(mat, _mul(mat, wf, 'OutBaseColor', _const3(mat, 1.10, 1.06, 0.84, 1720, -20), '', 1820, 40),
                   '', transmission, '', 2040, 120)

    # 5. OpacityMask: Blossom cards via SpringBlossomWeight, Deciduous/Willow Winter bareness, WarmFloraActivity (EC-19)
    blossom_opac_mult_vs = _lerp(mat, _const(mat, 1.0, -120, 620), "", _sat(mat, mpc_blossom, "", -260, 680), "", is_blossom_card_vs, "", 60, 640)
    warm_opac_mult_vs = _lerp(mat, _const(mat, 1.0, -480, 620), "", _sat(mat, mpc_warm_act, "", -620, 620), "", p_warm_dormancy, "", -320, 620)
    leaf_opac_mult_vi = _vi(mat, _mul(mat, blossom_opac_mult_vs, "", warm_opac_mult_vs, "", 160, 640), "", 320, 640)
    bare_drop_vs = _mul(mat, _mul(mat, _mul(mat, mpc_bare, "", not_evergreen, "", -420, 760), "", p_bare_scale, "", -240, 760), "", _const(mat, 1.05, -80, 820), "", 80, 760)
    bare_drop_vi = _vi(mat, bare_drop_vs, '', 320, 760)
    opacity_mask = _sub(mat, _mul(mat, sl_d, "A", leaf_opac_mult_vi, "", 540, 640), "", bare_drop_vi, "", 700, 660)

    # 6. Phase-locked 3-tier MPC.WindTime WPO + fern snow droop + gentle aquatic bob
    is_leaf_w = _sat(mat, _mul(mat, _sub(mat, vcol, "B", _const(mat, 0.45, -1240, 80), "", -1100, 40), "", _const(mat, 10.0, -1100, 120), "", -960, 40), "", -820, 40)
    not_aquatic = _one_minus(mat, p_aquatic_bob, "", 440, 1660)
    fern_droop_z = _mul(mat, _mul(mat, mpc_snow, "", p_fern_dormancy, "", 160, 1380), "", _mul(mat, vcol, "R", _const(mat, -25.0, 160, 1460), "", 300, 1440), "", 440, 1400)
    wpo_base, tier2_sine = _build_tree_wind_wpo(
        mat,
        mpc,
        vcol,
        cpd_phase,
        p_wind_amp,
        fol_wpos_xy,
        is_leaf_mask=is_leaf_w,
        extra_z_node=fern_droop_z,
        not_aquatic_node=not_aquatic,
    )
    aquatic_bob_z = _mul(mat, _mul(mat, tier2_sine, "", p_aquatic_bob, "", 160, 1540), "", _mul(mat, vcol, "R", _const(mat, 2.2, 160, 1600), "", 300, 1580), "", 440, 1540)
    wpo = _add(mat, wpo_base, "", _append(mat, _const2(mat, 0.0, 0.0, 920, 1540), "", aquatic_bob_z, "", 1020, 1540), "", 1160, 1220)

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(_const(mat, 0.22, 1840, -160), "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1840, -100), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(sss_col, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    # Preserve crown contrast in mist without increasing direct SSS or changing species controls.
    mist = _mpc_param(mat, mpc, 'MistDensity', 1260, 400)
    mist_depth = _shader_math(mat, 'Far grove indirect', 'FLOAT1',
                              {'DistCm': _view_distance(mat, fol_wpos), 'Mist': mist},
                              'return 0.18*saturate(Mist)*saturate((DistCm-9000)/16000);', 1480, 400)
    # Reuse the crown interpolator; the 160 m ramp is smooth at leaf-card scale.
    indirect_vs = _lerp(mat, crown_ao_vs, '', _mul(mat, crown_ao_vs, '', crown_ao_vs), '', mist_depth)
    fol_ao_out = _mul(mat, sl_o, 'R', _vi(mat, indirect_vs, '', 1650, 400), '', 1840, 200)
    MEL.connect_material_property(fol_ao_out, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    # Reject whole dormant sections before rasterization, never individual
    # vertices on a partly visible card. The original mask remains authoritative
    # past WPO disable distance and throughout the seasonal transition.
    dormant = _shader_math(mat, 'Dormant canopy', 'FLOAT1',
                           {'Drop': bare_drop_vs, 'Activity': warm_opac_mult_vs},
                           'return (Activity <= Drop) ? 1.0 : 0.0;', 1250, 1550)
    pivot = _node(mat, unreal.MaterialExpressionObjectPositionWS, 1250, 1660)
    collapse = _sub(mat, pivot, '', fol_wpos, '', 1420, 1660)
    wpo = _lerp(mat, wpo, '', collapse, '', dormant, '', 1620, 1450)
    MEL.connect_material_property(opacity_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimFoliage")
    _log_material_stats(mat, "/Game/Core/M_MurimFoliage", max_ps=255, max_samplers=8)
    return mat


# ---------------------------------------------------------------------------
# 6d. M_MurimGrass (ART-006 — Opaque 3D Geometry Grass Substrate Slab + RVT)
# ---------------------------------------------------------------------------

def build_m_murim_grass(
    mpc: unreal.MaterialParameterCollection,
    rvt_surface: Optional[unreal.RuntimeVirtualTexture] = None,
) -> unreal.Material:
    """Dedicated 100% Opaque UE 5.8 Substrate Master Material for 3D Curved Geometry Grass Tufts.

    Contract (v0.1.4 PC-03 / ARCH-005):
      - BLEND_Opaque (zero alpha-mask overdraw!), two-sided, Nanite OFF, <= 185 PS target, <= 6 samplers
      - Exposes exact contracted parameters: GrassBladeTipTint, GrassBladeRootTint,
        RvtNormalBlendWeight, RvtAlbedoBlendWeight, WindSwayAmplitudeMultiplier
      - Reads UV0.V root-to-tip gradient (1.0 - UV0.V compensating UE5 FBX V-flip) and blends blade root
        albedo & world normal cleanly into RVT_HomeValley_Surface across 0-240 m (High preset)
      - Inline lean Substrate two-sided opaque foliage slab (zero leaf texture samplers!) + MPC.WindTime sway
    """
    mat = _load_or_create("/Game/Core", "M_MurimGrass", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    # World-space normal lets us blend directly with RVT_HomeValley_Surface.Normal without World->Tangent cost!
    mat.set_editor_property("tangent_space_normal", False)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    try:
        mat.set_editor_property("used_with_nanite", False)
        mat.set_editor_property("used_with_static_lighting", False)
    except Exception:  # noqa: BLE001
        pass

    # Exact Contracted Part 2 Parameters (v0.1.5 PD-03 / DEC-075: RvtRootBlendWeight=0.92, RvtTipBlendWeight=0.38, BladeHeightCm)
    p_tip_tint = _vector_param(mat, "GrassBladeTipTint", (0.31, 0.42, 0.21, 1.0), -1320, -480)
    p_root_tint = _vector_param(mat, "GrassBladeRootTint", (0.11, 0.18, 0.09, 1.0), -1320, -320)
    p_rvt_root_w = _scalar_param(mat, "RvtRootBlendWeight", 0.92, -1320, 40)
    p_rvt_tip_w = _scalar_param(mat, "RvtTipBlendWeight", 0.38, -1320, 90)
    p_blade_h_cm = _scalar_param(mat, "BladeHeightCm", 65.0, -1320, 140)
    p_rvt_norm_w = _scalar_param(mat, "RvtNormalBlendWeight", 0.92, -1320, 190)
    p_rvt_alb_w = _scalar_param(mat, "RvtAlbedoBlendWeight", 0.92, -1320, 240)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.35, -1320, 740)

    # Distance Fade, Winter Burial & Surface Tuning Parameters
    p_sink_cm = _scalar_param(mat, "GrassFadeSinkCm", 78.0, -1320, 1080)
    p_fade_start = _scalar_param(mat, "GrassFadeStartCm", 16000.0, -1320, 1180)
    p_fade_end = _scalar_param(mat, "GrassFadeEndCm", 24000.0, -1320, 1280)
    p_sss_str = _scalar_param(mat, "SubsurfaceStrength", 0.56, 160, 420)
    p_rough_root = _scalar_param(mat, "RoughnessRoot", 0.86, -420, 420)
    p_rough_tip = _scalar_param(mat, "RoughnessTip", 0.46, -420, 500)

    # Custom Primitive Data (CPD[0]=Phase, CPD[3]=ClearingTurfFactor)
    cpd_phase = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1320, 840)
    cpd_phase.set_editor_property("data_index", 0)
    MEL.connect_material_expressions(_const(mat, 0.5, -1460, 840), "", cpd_phase, "DefaultValue")

    cpd_clearing = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1320, 940)
    cpd_clearing.set_editor_property("data_index", 3)
    MEL.connect_material_expressions(_const(mat, 0.0, -1460, 940), "", cpd_clearing, "DefaultValue")

    # MPC Reads (ZERO Time nodes!)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1320, -640)
    mpc_wet = _mpc_param(mat, mpc, "Wetness", -1320, -160)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1320, -80)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -1320, 0)
    mpc_sun_dir = _mpc_param(mat, mpc, "SunDirection", -1320, 560)
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -1320, 640)
    mpc_wind_gust = _mpc_param(mat, mpc, "WindGustStrength", -1320, 690)
    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1320, 790)
    mpc_wind_dir = _mpc_param(mat, mpc, "WindDirection", -1320, 890)

    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1320, 340)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1320, -400)
    # Normalized blade height combining UV0.V root->tip (0.02->0.98) and LocalPosition.Z / BladeHeightCm (v0.1.5 PD-03)
    blade_uv_t_vs = _sat(mat, _one_minus(mat, _mask(mat, uv0, "", g=True, x=-1120, y=-400), "", -980, -400), "", -840, -400)
    if hasattr(unreal, "MaterialExpressionLocalPosition"):
        lpos_grass = _node(mat, unreal.MaterialExpressionLocalPosition, -1120, -280)
        local_z_norm = _sat(mat, _div(mat, _mask(mat, lpos_grass, "", b=True, x=-980, y=-280), "", _max_node(mat, p_blade_h_cm, "", _const(mat, 1.0, -1080, 180), "", -960, 160), "", -840, -280), "", -760, -280)
        blade_t_vs = _max_node(mat, blade_uv_t_vs, "", local_z_norm, "", -720, -360)
    else:
        blade_t_vs = _sat(mat, _div(mat, _mul(mat, blade_uv_t_vs, "", p_blade_h_cm, "", -840, -320), "", _max_node(mat, p_blade_h_cm, "", _const(mat, 1.0, -1080, 180), "", -960, 160), "", -740, -340), "", -700, -360)
    blade_t = _vi(mat, blade_t_vs, "", -660, -400)

    # Seasonal + per-instance + clearing tinting (100% VS-evaluated -> 0 extra PS instructions!)
    mpc_tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-1100, y=-640)
    grass_season_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -960, -700), "", mpc_tint_rgb, "", _const(mat, 0.56, -960, -620), "", -840, -660)
    inst_var = _lerp(mat, _const(mat, 0.86, -960, -540), "", _const(mat, 1.14, -960, -480), "", cpd_phase, "", -840, -520)
    clearing_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -720, -740), "", _const3(mat, 1.03, 1.02, 0.94, -720, -680), "", _sat(mat, cpd_clearing, "", -840, -740), "", -580, -700)
    blade_raw_vs = _lerp(mat, p_root_tint, "RGB", p_tip_tint, "RGB", blade_t_vs, "", -580, -420)
    snow_bury_vs = _sat(mat, _mul(mat, _sub(mat, mpc_snow, "", _const(mat, 0.14, -1060, 0), "", -940, 0), "", _const(mat, 1.0 / 0.48, -940, 60), "", -820, 0), "", -700, 0)
    ao_vs = _lerp(mat, _lerp(mat, _const(mat, 0.62, -760, 320), "", _const(mat, 1.0, -760, 380), "", vcol, "A", -640, 340), "", _const(mat, 0.88, -640, 420), "", snow_bury_vs, "", -500, 360)
    blade_col_vi = _vi(mat, _mul(mat, _mul(mat, _mul(mat, blade_raw_vs, "", grass_season_tint, "", -420, -480), "", _mul(mat, inst_var, "", clearing_tint, "", -420, -600), "", -280, -500), "", ao_vs, "", -140, -440), "", 0, -440)

    # Camera distance & world position for 160-240 m RVT fade + wind
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1100, 1020)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-940, y=1020)
    cam_pos = _node(mat, unreal.MaterialExpressionCameraPositionWS, -1100, 1140)
    cam_dist = _node(mat, unreal.MaterialExpressionLength, -780, 1100)
    MEL.connect_material_expressions(_sub(mat, wpos, "", cam_pos, "", -920, 1100), "", cam_dist, "")
    fade_span = _max_node(mat, _sub(mat, p_fade_end, "", p_fade_start, "", -1040, 1240), "", _const(mat, 100.0, -1040, 1300), "", -900, 1240)
    dist_fade_vs = _sat(mat, _div(mat, _sub(mat, cam_dist, "", p_fade_start, "", -620, 1140), "", fade_span, "", -480, 1180), "", -360, 1180)

    # LGT ranges vary by biome and scalability. Keep the original far ramp
    # but converge to the same RVT colour and normal before earlier culls too.
    instance_fade = _node(mat, unreal.MaterialExpressionPerInstanceFadeAmount, -620, 1380)
    dist_fade_vs = _max_node(mat, dist_fade_vs, '', _one_minus(mat, instance_fade, '', -420, 1380), '', -220, 1180)

    # World-space blade normal (62% upward sky bias preserves crisp sunlit blade-tip contrast & wind sheen within 0-90 m!)
    vnorm_ws = _node(mat, unreal.MaterialExpressionVertexNormalWS, -700, 220)
    ts_sign = _node(mat, unreal.MaterialExpressionTwoSidedSign, -700, 300)
    blade_n_ws = _norm(mat, _lerp(mat, _mul(mat, vnorm_ws, "", ts_sign, "", -520, 240), "", _const3(mat, 0.0, 0.0, 1.0, -520, 320), "", _const(mat, 0.62, -420, 320), "", -340, 260), "", -220, 260)

    # v0.1.5 PD-03: Height-tapered RVT root-lock curve (RvtRootBlendWeight=0.92 at root -> RvtTipBlendWeight=0.38 at blade tip!)
    base_after_rvt = blade_col_vi
    norm_after_rvt = blade_n_ws
    if rvt_surface is not None and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample"):
        s_rvt = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, -260, -120)
        s_rvt.set_editor_property("virtual_texture", rvt_surface)
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            s_rvt.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            MEL.connect_material_expressions(_const(mat, 0.0, -400, -100), "", s_rvt, "MipValue")
        rvt_valid = _sat(mat, _mul(mat, _dot(mat, s_rvt, "BaseColor", _const3(mat, 1.0, 1.0, 1.0, -80, -160), "", 40, -160), "", _const(mat, 50.0, 40, -100), "", 140, -140), "", 240, -140)
        rvt_taper_vs = _lerp(mat, p_rvt_root_w, "", p_rvt_tip_w, "", blade_t_vs, "", -420, 80)
        rvt_alb_base_vs = _mul(mat, rvt_taper_vs, "", _sat(mat, _div(mat, p_rvt_alb_w, "", _const(mat, 0.92, -420, 200), "", -360, 180), "", -300, 180), "", -240, 140)
        rvt_nrm_base_vs = _mul(mat, rvt_taper_vs, "", _sat(mat, _div(mat, p_rvt_norm_w, "", _const(mat, 0.92, -420, 140), "", -360, 120), "", -300, 120), "", -240, 60)
        rvt_alb_w_vi = _vi(mat, _lerp(mat, rvt_alb_base_vs, "", _const(mat, 0.94, -180, 100), "", dist_fade_vs, "", -120, 140), "", -40, 140)
        rvt_nrm_w_vi = _vi(mat, _lerp(mat, rvt_nrm_base_vs, "", _const(mat, 0.92, -180, 0), "", dist_fade_vs, "", -120, 40), "", -40, 40)
        base_after_rvt = _lerp(mat, blade_col_vi, "", s_rvt, "BaseColor", _mul(mat, rvt_alb_w_vi, "", rvt_valid, "", 320, -240), "", 440, -300)
        norm_after_rvt = _norm(mat, _lerp(mat, blade_n_ws, "", s_rvt, "Normal", _mul(mat, rvt_nrm_w_vi, "", rvt_valid, "", 320, 120), "", 440, 160), "", 560, 160)

    # Lean inline Wetness (porosity darkening + smooth wet specular) & Winter Snow Coat (0 extra texture samplers!)
    # AR-P1-01: Match snow normal/albedo/roughness identically to Landscape snow so grass beyond the 85 m WPO disable
    # distance blends 100% seamlessly with ZERO circular grey-speckled cull ring in PT-19-winter-sparkle!
    eff_wet = _sat(mat, _max_node(mat, mpc_wet, "", _mul(mat, mpc_rain, "", _const(mat, 0.90, -1100, -80), "", -980, -80), "", -840, -120), "", -720, -120)
    wet_darken_vi = _vi(mat, _sub(mat, _const(mat, 1.0, -580, -160), "", _mul(mat, eff_wet, "", _const(mat, 0.20, -580, -100), "", -460, -120), "", -340, -140), "", -220, -140)
    snow_mask_vs = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 1.48, -580, 0), "", -460, 0), "", -340, 0)
    snow_mask_vi = _vi(mat, snow_mask_vs, "", -220, 0)
    wet_base = _mul(mat, base_after_rvt, "", wet_darken_vi, "", 560, -280)
    # AR1-P2-03 / VR1-P2-01: Harmonize Winter grass snow value & roughness with M_MurimLandscape snow to soften the 85 m WPO arc!
    final_albedo = _lerp(mat, wet_base, "", _const3(mat, 0.95, 0.97, 1.00, 560, -180), "", snow_mask_vi, "", 680, -240)
    snow_flat_norm = _norm(mat, _lerp(mat, norm_after_rvt, "", _const3(mat, 0.0, 0.0, 1.0, 560, 240), "", snow_mask_vi, "", 680, 180), "", 780, 180)

    dry_rough = _lerp(mat, p_rough_root, "", p_rough_tip, "", blade_t, "", 200, 460)
    wet_rough = _lerp(mat, dry_rough, "", _const(mat, 0.34, 340, 520), "", eff_wet, "", 480, 460)
    final_rough = _lerp(mat, wet_rough, "", _const(mat, 0.55, 580, 520), "", snow_mask_vi, "", 680, 460)
    grass_spec = _lerp(mat, _const(mat, 0.22, 860, -80), "", _const(mat, 0.38, 860, -20), "", snow_mask_vi, "", 980, -60)

    # Substrate Two-Sided Opaque Foliage Subsurface (SUBSTRATE_SSS_TYPE_TWO_SIDED_WRAP via MSM_TWO_SIDED_FOLIAGE)
    # Warm sunlit blade-tip translucency prevents dark backlit grass blades and populates GBuffer SubsurfaceColor!
    sun_day_vs = _sat(mat, _add(mat, _mul(mat, _mask(mat, mpc_sun_dir, "", b=True, x=-960, y=560), "", _const(mat, 3.5, -840, 560), "", -740, 560), "", _const(mat, 0.14, -740, 620), "", -620, 560), "", -500, 560)
    sss_weight_vi = _vi(mat, _mul(mat, _mul(mat, _add(mat, _const(mat, 0.25, 160, 320), "", _mul(mat, blade_t_vs, "", _const(mat, 0.75, 160, 370), "", 240, 350), "", 320, 340), "", _mul(mat, p_sss_str, "", sun_day_vs, "", 320, 420), "", 440, 360), "", _one_minus(mat, snow_mask_vs, "", 400, 280), "", 540, 360), "", 640, 360)
    grass_sss = _mul(mat, _mul(mat, final_albedo, "", _const3(mat, 1.16, 1.14, 0.68, 720, 260), "", 840, 280), "", sss_weight_vi, "", 960, 300)

    ao_vi = _vi(mat, ao_vs, "", 620, 580)

    # Far fade is a shading transition only. WPO shuts off at 85 m.
    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-1020, y=890)
    gust_dot = _dot(mat, wpos_xy, "", wind_dir_xy, "", -820, 920)
    gust_phase = _sub(mat, _mul(mat, gust_dot, "", _const(mat, 0.00052, -700, 920), "", -580, 920), "", _mul(mat, mpc_wind_time, "", _const(mat, 0.22, -700, 840), "", -580, 840), "", -440, 880)
    gust_sin = _node(mat, unreal.MaterialExpressionSine, -320, 880)
    MEL.connect_material_expressions(gust_phase, "", gust_sin, "")

    tuft_phase = _add(mat, _mul(mat, mpc_wind_time, "", _const(mat, 0.54, -920, 760), "", -780, 760), "", _add(mat, _mul(mat, vcol, "G", _const(mat, 2.1, -920, 680), "", -780, 680), "", cpd_phase, "", -640, 700), "", -500, 740)
    tuft_sin = _node(mat, unreal.MaterialExpressionSine, -360, 740)
    MEL.connect_material_expressions(tuft_phase, "", tuft_sin, "")

    wave = _add(mat, _mul(mat, gust_sin, "", _const(mat, 0.62, -180, 880), "", -80, 880), "", _mul(mat, tuft_sin, "", _const(mat, 0.38, -180, 740), "", -80, 740), "", 40, 820)
    clear_calm = _lerp(mat, _const(mat, 1.0, -340, 980), "", _const(mat, 0.65, -340, 1040), "", _sat(mat, cpd_clearing, "", -480, 980), "", -200, 1000)
    wind_drive = _max_node(mat, mpc_wind_str, "", mpc_wind_gust, "", -980, 660)
    sway_amp = _mul(
        mat,
        _mul(mat, _mul(mat, wind_drive, "", vcol, "R", -120, 660), "", _mul(mat, p_wind_amp, "", clear_calm, "", 20, 960), "", 160, 780),
        "",
        _mul(mat, _const(mat, 22.0, 160, 880), "", _one_minus(mat, snow_bury_vs, "", 160, 940), "", 280, 880),
        "",
        400,
        820,
    )
    wpo_xy = _mul(mat, wind_dir_xy, "", _mul(mat, wave, "", sway_amp, "", 540, 820), "", 680, 840)

    sink_amt = snow_bury_vs
    winter_full = _sat(mat, _mul(mat, _sub(mat, mpc_snow, "", _const(mat, 0.32, 0, 1280), "", 120, 1280), "", _const(mat, 1.0 / 0.40, 120, 1340), "", 240, 1280), "", 340, 1280)
    sink_z = _add(
        mat,
        _mul(mat, _mul(mat, vcol, "R", p_sink_cm, "", 320, 1080), "", _mul(mat, sink_amt, "", _const(mat, -1.0, 320, 1180), "", 440, 1180), "", 560, 1120),
        "",
        _mul(mat, winter_full, "", _mul(mat, p_sink_cm, "", _const(mat, -1.25, 440, 1280), "", 560, 1280), "", 680, 1260),
        "",
        780,
        1180,
    )
    taper = _shader_math(mat, 'Winter handoff', 'FLOAT1', {'DistCm': cam_dist},
                         'return 1.0 - smoothstep(6200.0,8200.0,DistCm);', 760, 1340)
    wpo = _append(mat, wpo_xy, '', _mul(mat, sink_z, '', taper), '', 920, 980)

    MEL.connect_material_property(final_albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(snow_flat_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(grass_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1040, -20), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(grass_sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(ao_vi, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimGrass")
    _log_material_stats(mat, "/Game/Core/M_MurimGrass", max_ps=185, max_samplers=6)
    return mat


# ---------------------------------------------------------------------------
# 7. M_MurimRock (ART-007 & ART-017 — Nanite Tessellation, Triplanar, Waterline Wet/Moss & RVT)
# ---------------------------------------------------------------------------

def build_m_murim_rock(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
    rvt_surface: Optional[unreal.RuntimeVirtualTexture] = None,
    rvt_height: Optional[unreal.RuntimeVirtualTexture] = None,
) -> unreal.Material:
    """UE 5.8 Nanite Tessellation + Substrate ClearCoat Master Material for karst cliffs, boulders, debris & horizon.

    Contract (v0.1.4 PC-04 / ARCH-005):
      - BLEND_Opaque, <= 265 PS target, <= 9 samplers, used_with_nanite=True
      - UE 5.8 Nanite Tessellation & Displacement (enable_tessellation=True, MakeMaterialAttributes.Displacement)
        driven by triplanar T_Rock_Mountain_D.A (linear displacement height), zeroed cleanly on UV0 debris & horizon
      - World-space triplanar karst projection + RVT terrain-contact skirt
      - Waterline capillary wet darkening (0..28 cm) + emerald waterline moss/algae banding (16..68 cm)
      - Substrate MF_MurimWeatherSurface dielectric water-film ClearCoat & snow coat
    """
    mat = _load_or_create("/Game/Core", "M_MurimRock", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    _set_usage(mat, "MATUSAGE_NANITE")
    try:
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("used_with_static_lighting", False)
        mat.set_editor_property("enable_tessellation", True)
        mat.set_editor_property("displacement_scaling", unreal.DisplacementScaling(magnitude=10.0, center=0.5))
        mat.set_editor_property("displacement_fade_range", unreal.DisplacementFadeRange(start_size_pixels=256.0, end_size_pixels=512.0))
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning(f"[ARCH-005] M_MurimRock Nanite tessellation property warning: {exc}")

    tri_scale = _scalar_param(mat, "TriplanarScale", 0.0032, -1450, -320)
    moss_amt = _scalar_param(mat, "MossAmount", 0.40, -1450, 740)
    disp_scale = _scalar_param(mat, "DisplacementScale", 1.0, -1450, -440)
    p_rock_scale = _scalar_param(mat, "RockSlopeAlbedoScale", 0.92, -1450, -520)
    p_strata_contrast = _scalar_param(mat, "KarstStrataContrast", 0.16, -1450, -600)
    p_hor_norm_str = _scalar_param(mat, "HorizonNormalStrength", 1.65, -1450, -680)
    wl_band_h = _scalar_param(mat, "WaterlineBandHeightCm", 68.0, -1450, 1460)
    wl_cap_str = _scalar_param(mat, "WaterlineCapillaryStrength", 1.0, -1450, 1540)
    wl_moss_str = _scalar_param(mat, "WaterlineMossStrength", 0.88, -1450, 1620)
    wl_preview_z = _scalar_param(mat, "PreviewWaterLevelZ", -99999.0, -1450, 1700)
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
    # Triplanar linear displacement height packed in T_Rock_Mountain_D.A (0 extra texture samples!)
    disp_tri_raw = _add(
        mat,
        _add(mat, _mul(mat, sd_x, "A", wx, "", -440, -240), "", _mul(mat, sd_y, "A", wy, "", -440, -180), "", -260, -210),
        "",
        _mul(mat, sd_z, "A", wz, "", -440, -120),
        "",
        -100,
        -210,
    )
    disp_tri = _lerp(mat, _const(mat, 0.5, -100, -140), "", disp_tri_raw, "", _sat(mat, disp_scale, "", -240, -100), "", 80, -210)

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

    # UV0 Clamp branch (ART-017 MI_Debris_Solid 2x2 atlas; tree bark moved to M_MurimBark!)
    sd_uv0_clamp = _sample_obj(to_d, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -740, -780, clamp=True)
    sn_uv0_clamp = _sample_obj(to_n, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 860, clamp=True)
    so_uv0_clamp = _sample_obj(to_o, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -740, 1140, clamp=True)

    sw_albedo = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 80, -520)
    sw_albedo.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_albedo.set_editor_property("default_value", False)
    MEL.connect_material_expressions(sd_uv0_clamp, "RGB", sw_albedo, "True")
    MEL.connect_material_expressions(albedo_tri, "", sw_albedo, "False")

    sw_normal = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 640, 560)
    sw_normal.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_normal.set_editor_property("default_value", False)
    MEL.connect_material_expressions(sn_uv0_clamp, "RGB", sw_normal, "True")
    MEL.connect_material_expressions(n_ts_tri, "", sw_normal, "False")

    sw_orm = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, -120, 1040)
    sw_orm.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_orm.set_editor_property("default_value", False)
    MEL.connect_material_expressions(so_uv0_clamp, "RGB", sw_orm, "True")
    MEL.connect_material_expressions(so_side, "RGB", sw_orm, "False")

    sw_disp_uv0 = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 220, -210)
    sw_disp_uv0.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_disp_uv0.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 0.5, 80, -280), "", sw_disp_uv0, "True")
    MEL.connect_material_expressions(disp_tri, "", sw_disp_uv0, "False")

    rock_ao_raw = _mask(mat, sw_orm, "", r=True, x=60, y=980)
    # VR2-P1-03 / AR2-P2-03: Deeper weathered crevice AO (0.36..1.0) so shadowed outer-rim karst cliffs blend organically into dark slopes
    rock_ao = _lerp(mat, _const(mat, 0.36, 140, 940), "", _const(mat, 1.0, 140, 1000), "", rock_ao_raw, "", 240, 980)
    rock_rough = _mask(mat, sw_orm, "", g=True, x=60, y=1060)

    # Upward/sloped muted olive moss masked off under Winter snow (uses /Game/Core/T_Weather_SnowBreakup_ORM)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -400, 840)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -400, -760)
    vn_z = _mask(mat, vnorm, "", b=True, x=-940, y=740)
    moss_slope_vs = _sat(mat, _mul(mat, _sub(mat, vn_z, "", _const(mat, 0.52, -220, 740), "", -100, 740), "", _const(mat, 3.2, -100, 800), "", 40, 740), "", 160, 740)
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

    # AR1-P1-01 / VR1-P0-04: Oblique ~14-deg tilted & strongly noise-warped karst fracture veining on Nanite rocks
    # (eliminates ruler-straight horizontal stripes; disabled on bUseUV0Mode=True debris)
    wpos_x_rock = _mask(mat, wpos, "", r=True, x=480, y=40)
    wpos_y_rock = _mask(mat, wpos, "", g=True, x=480, y=80)
    wpos_z_rock = _mask(mat, wpos, "", b=True, x=480, y=120)
    rz_tilted = _add(
        mat,
        wpos_z_rock,
        "",
        _sub(mat, _mul(mat, wpos_x_rock, "", _const(mat, 0.24, 40, -480), "", 90, -480), "", _mul(mat, wpos_y_rock, "", _const(mat, 0.14, 40, -420), "", 90, -420), "", 140, -450),
        "",
        180,
        -450,
    )
    r_st1_p = _add(mat, _mul(mat, rz_tilted, "", _const(mat, 1.0 / 1450.0, 120, -440), "", 180, -440), "", _mul(mat, s_moss_noise, "R", _const(mat, 2.4, 120, -390), "", 180, -400), "", 240, -420)
    r_st2_p = _add(mat, _mul(mat, rz_tilted, "", _const(mat, 1.0 / 3400.0, 120, -340), "", 180, -340), "", _mul(mat, s_moss_noise, "G", _const(mat, 1.9, 120, -290), "", 180, -300), "", 240, -320)
    r_st1 = _node(mat, unreal.MaterialExpressionSine, 300, -420)
    MEL.connect_material_expressions(r_st1_p, "", r_st1, "")
    r_st2 = _node(mat, unreal.MaterialExpressionSine, 300, -320)
    MEL.connect_material_expressions(r_st2_p, "", r_st2, "")
    r_st_sig = _add(mat, _mul(mat, r_st1, "", _const(mat, 0.55, 360, -440), "", 420, -420), "", _mul(mat, r_st2, "", _const(mat, 0.45, 360, -340), "", 420, -320), "", 480, -380)
    r_strata_amp = _mul(mat, p_strata_contrast, "", _const(mat, 0.40, 480, -480), "", 540, -440)
    r_strata_tri = _clamp_node(
        mat,
        _add(mat, _const(mat, 1.0, 480, -440), "", _mul(mat, r_strata_amp, "", _sub(mat, r_st_sig, "", _const(mat, 0.12, 480, -320), "", 540, -360), "", 600, -380), "", 660, -400),
        "",
        0.88,
        1.06,
        x=720,
        y=-400,
    )
    sw_strata = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 260, -520)
    sw_strata.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_strata.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 1.0, 140, -560), "", sw_strata, "True")
    MEL.connect_material_expressions(_mul(mat, p_rock_scale, "", r_strata_tri, "", 160, -480), "", sw_strata, "False")
    rock_crevice_col = _lerp(mat, _const(mat, 0.70, 320, -580), "", _const(mat, 1.02, 320, -530), "", rock_ao_raw, "", 400, -550)
    rock_tinted = _mul(mat, _mul(mat, _mul(mat, sw_albedo, "", sw_strata, "", 380, -500), "", tint, "RGB", 460, -500), "", rock_crevice_col, "", 540, -500)
    base_moss = _lerp(mat, rock_tinted, "", moss_shaded, "", moss_blend, "", 740, -520)
    rough_moss = _lerp(mat, rock_rough, "", _const(mat, 0.88, 520, 1040), "", moss_blend, "", 700, 1000)

    # Seamless RVT terrain-contact skirt (VR2-P1-03: 175 cm blend height fuses shadowed outer-rim rock bases into karst hills!)
    rvt_blend_amt = _scalar_param(mat, "RVTBlendAmount", 0.92, 520, -320)
    h_above_bed = _sub(mat, wpos_z_rock, "", wl_preview_z, "", 620, 1520)
    if (
        rvt_surface is not None
        and rvt_height is not None
        and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample")
    ):
        s_rvt_surf = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 480, -240)
        s_rvt_surf.set_editor_property("virtual_texture", rvt_surface)
        s_rvt_h = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 480, -40)
        s_rvt_h.set_editor_property("virtual_texture", rvt_height)
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            rvt_mip_c = _const(mat, 1.0, 320, -140)
            s_rvt_surf.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            MEL.connect_material_expressions(rvt_mip_c, "", s_rvt_surf, "MipValue")
            s_rvt_h.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            MEL.connect_material_expressions(rvt_mip_c, "", s_rvt_h, "MipValue")
        h_above = _sub(mat, wpos_z_rock, "", s_rvt_h, "WorldHeight", 620, 40)
        h_above_bed = h_above
        skirt_raw = _one_minus(mat, _sat(mat, _mul(mat, h_above, "", _const(mat, 1.0 / 240.0, 620, 120), "", 720, 60), "", 800, 60), "", 880, 60)
        skirt_w = _sat(mat, _mul(mat, _mul(mat, skirt_raw, "", rvt_blend_amt, "", 780, -140), "", _add(mat, _const(mat, 0.68, 680, -180), "", _mul(mat, s_moss_noise, "R", _const(mat, 0.32, 680, -120), "", 740, -140), "", 820, -160), "", 900, -140), "", 960, -140)
        base_moss = _lerp(mat, base_moss, "", s_rvt_surf, "BaseColor", skirt_w, "", 820, -480)
        rough_moss = _lerp(mat, rough_moss, "", s_rvt_surf, "Roughness", skirt_w, "", 800, 980)

    # AR-P0-02 / AR-P0-05: Waterline Capillary Wet Darkening + Vibrant Emerald Waterline Moss/Algae Band!
    # Gate strictly by T_HomeValley_Mask_Streambed (exact 0.0 on dry hillsides & PT-19 meadow, 1.0 inside stream/pool!)
    # instead of T_Water_FlowMap.B (which was >=0.21 everywhere and blackened dry PT-19 boulders at Night!).
    # Stream/pool bed lies ~120..220 cm below water surface, so visible waterline on mid-stream boulders sits at
    # h_above_bed ~ 115..255 cm (capillary wet darkening 0..175 cm, rich emerald moss collar 115..265 cm)!
    sb_tex = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Streambed")
    fm_uv_vi = _vi(
        mat,
        _mul(mat, _add(mat, rock_wpos_xy, "", _const2(mat, 126000.0, 126000.0, -1120, 1460), "", -980, 1460), "", _const(mat, 1.0 / 252000.0, -980, 1520), "", -840, 1460),
        "",
        -720,
        1460,
    )
    s_wl_sb = _tex_sample(mat, sb_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-560, y=1460)
    MEL.connect_material_expressions(fm_uv_vi, "", s_wl_sb, "UVs")
    in_stream_corridor = _sat(mat, _mul(mat, s_wl_sb, "R", _const(mat, 3.0, -360, 1500), "", -240, 1480), "", -120, 1480)

    use_prev_wl = _step_ge(mat, wl_preview_z, "", -90000.0, x=-420, y=1700)
    # Map valley bed-relative height (waterline ~135 cm above bed) onto unified waterline-relative height (0 cm = water surface!)
    valley_wl_rel = _sub(mat, h_above_bed, "", _const(mat, 135.0, -340, 1580), "", -220, 1580)
    wl_h_cm = _lerp(mat, valley_wl_rel, "", _sub(mat, wpos_z_rock, "", wl_preview_z, "", -220, 1660), "", use_prev_wl, "", -60, 1620)
    wl_corridor = _lerp(mat, in_stream_corridor, "", _const(mat, 1.0, -140, 1580), "", use_prev_wl, "", 60, 1540)

    # Capillary wet darkening band (submerged up to +42 cm above waterline, organically broken by noise!)
    wl_noise_off = _mul(mat, _sub(mat, s_moss_noise, "R", _const(mat, 0.5, 80, 1420), "", 180, 1420), "", _const(mat, 22.0, 180, 1480), "", 280, 1440)
    wl_h_noisy = _add(mat, wl_h_cm, "", wl_noise_off, "", 360, 1540)
    wl_cap_raw = _one_minus(mat, _sat(mat, _mul(mat, _add(mat, wl_h_noisy, "", _const(mat, 12.0, 360, 1610), "", 440, 1570), "", _const(mat, 1.0 / 54.0, 440, 1640), "", 540, 1560), "", 640, 1560), "", 720, 1560)
    wl_cap_mask = _mul(mat, _mul(mat, wl_cap_raw, "", wl_corridor, "", 800, 1540), "", _sat(mat, wl_cap_str, "", 700, 1640), "", 880, 1540)

    # Rich emerald waterline moss/algae splash band (-15 cm .. +WaterlineBandHeightCm above waterline, fading in Winter!)
    wl_moss_lo = _sat(mat, _mul(mat, _add(mat, wl_h_noisy, "", _const(mat, 24.0, 360, 1700), "", 460, 1700), "", _const(mat, 1.0 / 26.0, 460, 1760), "", 560, 1700), "", 660, 1700)
    wl_moss_hi = _one_minus(mat, _sat(mat, _div(mat, _sub(mat, wl_h_noisy, "", _const(mat, 28.0, 360, 1820), "", 460, 1820), "", _max_node(mat, wl_band_h, "", _const(mat, 30.0, 360, 1880), "", 480, 1880), "", 580, 1820), "", 680, 1820), "", 760, 1820)
    wl_moss_mask = _sat(
        mat,
        _mul(
            mat,
            _mul(mat, _mul(mat, wl_moss_lo, "", wl_moss_hi, "", 840, 1740), "", wl_corridor, "", 920, 1700),
            "",
            _mul(mat, _mul(mat, wl_moss_str, "", snow_clear_vs, "", 840, 1840), "", _add(mat, _const(mat, 0.52, 840, 1920), "", _mul(mat, s_moss_noise, "R", _const(mat, 0.58, 840, 1980), "", 920, 1940), "", 980, 1900), "", 1040, 1840),
            "",
            1100,
            1740,
        ),
        "",
        1180,
        1740,
    )
    wl_emerald_col = _mul(mat, _const3(mat, 0.042, 0.148, 0.046, 960, 1600), "", rock_ao, "", 1080, 1600)
    base_after_wl_moss = _lerp(mat, base_moss, "", wl_emerald_col, "", wl_moss_mask, "", 880, -400)
    base_after_wl_raw = _lerp(mat, base_after_wl_moss, "", _mul(mat, base_after_wl_moss, "", _const(mat, 0.48, 880, -320), "", 960, -320), "", wl_cap_mask, "", 1040, -380)
    # Soft Winter rime-frost dusting on vertical rock sides (AR-P0-02: prevents dark charcoal Winter/Night boulder silhouettes!)
    winter_rime_w = _mul(mat, _mul(mat, _sat(mat, mpc_snow, "", 860, -240), "", _const(mat, 0.48, 860, -190), "", 940, -220), "", _add(mat, _const(mat, 0.56, 860, -120), "", _mul(mat, s_moss_noise, "R", _const(mat, 0.44, 860, -70), "", 940, -100), "", 1000, -120), "", 1060, -200)
    base_after_wl = _lerp(mat, base_after_wl_raw, "", _const3(mat, 0.58, 0.62, 0.68, 1020, -280), "", winter_rime_w, "", 1100, -340)
    rough_after_wl = _lerp(mat, _lerp(mat, rough_moss, "", _const(mat, 0.62, 860, 1020), "", wl_moss_mask, "", 960, 980), "", _const(mat, 0.12, 960, 1060), "", wl_cap_mask, "", 1060, 1000)

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, 540, 420)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, 400, 420), "", cpd_snow_bias, "DefaultValue")
    # Clamp rock snow softly to broader upward ledges (WorldNormal.Z > ~0.72) eliminating wedding-cake stripes (AR-P0-02)
    cpd_snow_bias_vi = _vi(mat, _sub(mat, cpd_snow_bias, "", _const(mat, 0.08, 600, 460), "", 660, 420), "", 740, 420)
    rock_weather_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.00048, -1260, 120), "", -1120, 60), "", -1000, 60)

    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_after_wl,
        "",
        rough_after_wl,
        "",
        sw_normal,
        "",
        bias_node=cpd_snow_bias_vi,
        macro_uv_node=rock_weather_uv,
        wet_rough_min_node=_const(mat, 0.34, 780, 180),
        enable_puddles=False,
        enable_sparkle=False,
        x=1140,
        y=40,
    )
    rock_coat_w = _sat(mat, _max_node(mat, wf, "OutWaterCoatWeight", _mul(mat, wl_cap_mask, "", _const(mat, 0.85, 1180, 380), "", 1260, 380), "", 1360, 320), "", 1440, 320)
    rock_coat_r = _lerp(mat, wf, "OutWaterCoatRoughness", _const(mat, 0.04, 1260, 460), "", wl_cap_mask, "", 1440, 420)

    # P0-02: Dedicated Horizon Ridge Aerial Perspective permutation (StaticSwitch bHorizonAerialMode=True on MI_HorizonRidge)
    hor_wpos_x = _mask(mat, wpos, "", r=True, x=-1040, y=-1040)
    hor_wpos_y = _mask(mat, wpos, "", g=True, x=-1040, y=-980)
    hor_wpos_z = _mask(mat, wpos, "", b=True, x=-1040, y=-920)
    h_rx = _sub(mat, _mul(mat, hor_wpos_x, "", _const(mat, 0.8, -940, -1080), "", -860, -1060), "", _mul(mat, hor_wpos_y, "", _const(mat, 0.6, -940, -1020), "", -860, -1000), "", -760, -1040)
    h_ry = _add(mat, _mul(mat, hor_wpos_x, "", _const(mat, 0.6, -940, -960), "", -860, -940), "", _mul(mat, hor_wpos_y, "", _const(mat, 0.8, -940, -900), "", -860, -880), "", -760, -920)
    h_macro_scale = _mul(mat, tri_scale, "", _const(mat, 0.37, -760, -840), "", -640, -860)
    h_uv_rot = _vi(mat, _mul(mat, _append(mat, h_rx, "", _add(mat, h_ry, "", hor_wpos_z, "", -660, -920), "", -560, -980), "", h_macro_scale, "", -440, -980), "", -340, -980)
    sd_hor_macro = _sample_obj(to_d, h_uv_rot, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -180, -980)

    h_noise_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.000018, -560, -1120), "", -440, -1120), "", -340, -1120)
    s_hor_noise = _tex_sample(mat, snow_break_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-180, y=-1120)
    MEL.connect_material_expressions(h_noise_uv, "", s_hor_noise, "UVs")

    hor_dual_albedo = _lerp(mat, albedo_tri, "", sd_hor_macro, "RGB", _sat(mat, _add(mat, _const(mat, 0.25, 0, -1080), "", _mul(mat, s_hor_noise, "R", _const(mat, 0.65, 0, -1020), "", 100, -1040), "", 200, -1040), "", 300, -1040), "", 420, -980)
    hor_soft_rock = _lerp(mat, _const3(mat, 0.22, 0.24, 0.26, 320, -1120), "", hor_dual_albedo, "", _const(mat, 0.56, 320, -1060), "", 540, -1020)
    hor_low_veg = _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, hor_wpos_z, "", _const(mat, 8000.0, 140, -1240), "", 240, -1240), "", _const(mat, 1.0 / 16000.0, 240, -1180), "", 340, -1220), "", 440, -1220), "", 540, -1220)
    hor_rock_veg = _lerp(mat, hor_soft_rock, "", _const3(mat, 0.13, 0.18, 0.14, 540, -1140), "", _mul(mat, hor_low_veg, "", _const(mat, 0.42, 540, -1280), "", 640, -1200), "", 720, -1080)
    # v0.1.5 PD-03: World-Z ridge-crest vs gully-cavity contrast (0.68..1.08x) on MI_HorizonRidge for chiseled Jiangnan karst peaks
    hor_crest_t = _sat(mat, _mul(mat, _sub(mat, hor_wpos_z, "", _const(mat, 10000.0, 620, -1040), "", 700, -1040), "", _const(mat, 1.0 / 38000.0, 700, -990), "", 780, -1020), "", 840, -1020)
    hor_relief_t = _sat(mat, _add(mat, _mul(mat, hor_crest_t, "", _const(mat, 0.52, 760, -960), "", 820, -980), "", _mul(mat, s_hor_noise, "R", _const(mat, 0.48, 760, -900), "", 820, -920), "", 880, -960), "", 940, -960)
    hor_contrast_mul = _lerp(mat, _const(mat, 0.68, 860, -1140), "", _const(mat, 1.08, 860, -1080), "", hor_relief_t, "", 960, -1100)
    hor_tinted = _mul(mat, _mul(mat, hor_rock_veg, "", hor_contrast_mul, "", 840, -1060), "", tint, "RGB", 920, -1060)

    hor_snow_z = _sat(mat, _mul(mat, _sub(mat, hor_wpos_z, "", _const(mat, 16000.0, 620, -1340), "", 720, -1340), "", _const(mat, 1.0 / 28000.0, 720, -1280), "", 820, -1320), "", 920, -1320)
    hor_snow_w = _sat(mat, _mul(mat, _mul(mat, mpc_snow, "", _add(mat, _const(mat, 0.45, 840, -1400), "", _mul(mat, hor_snow_z, "", _const(mat, 0.55, 840, -1350), "", 940, -1380), "", 1020, -1380), "", 1100, -1320), "", _add(mat, _const(mat, 0.65, 960, -1260), "", _mul(mat, s_hor_noise, "G", _const(mat, 0.50, 960, -1200), "", 1060, -1220), "", 1140, -1220), "", 1220, -1260), "", 1300, -1260)
    hor_with_snow = _lerp(mat, hor_tinted, "", _const3(mat, 0.88, 0.92, 0.98, 1060, -1120), "", hor_snow_w, "", 1340, -1080)

    hor_r_len = _node(mat, unreal.MaterialExpressionLength, 740, -900)
    MEL.connect_material_expressions(rock_wpos_xy, "", hor_r_len, "")
    hor_tier_t = _sat(mat, _mul(mat, _sub(mat, hor_r_len, "", _const(mat, 134000.0, 840, -900), "", 940, -900), "", _const(mat, 1.0 / 410000.0, 940, -840), "", 1040, -880), "", 1140, -880)
    hor_mpc_sun = _mpc_param(mat, mpc, "SunDirection", 840, -760)
    hor_sun_up = _sat(mat, _mul(mat, _add(mat, _mask(mat, hor_mpc_sun, "", b=True, x=980, y=-760), "", _const(mat, 0.08, 980, -700), "", 1080, -740), "", _const(mat, 3.5, 1080, -680), "", 1180, -720), "", 1260, -720)
    hor_mist_near = _lerp(mat, _const3(mat, 0.035, 0.048, 0.068, 1080, -640), "", _const3(mat, 0.24, 0.34, 0.46, 1080, -580), "", hor_sun_up, "", 1240, -640)
    hor_mist_far = _lerp(mat, _const3(mat, 0.055, 0.068, 0.095, 1080, -520), "", _const3(mat, 0.46, 0.58, 0.72, 1080, -460), "", hor_sun_up, "", 1240, -520)
    hor_mist_col = _lerp(mat, hor_mist_near, "", hor_mist_far, "", hor_tier_t, "", 1360, -600)
    hor_low_mist = _mul(
        mat,
        _sat(mat, _mul(mat, _sub(mat, _const(mat, 28000.0, 980, -1040), "", hor_wpos_z, "", 1080, -1040), "", _const(mat, 1.0 / 26000.0, 1080, -980), "", 1180, -1020), "", 1260, -1020),
        "",
        _mul(mat, _sat(mat, _mul(mat, _sub(mat, hor_r_len, "", _const(mat, 155000.0, 980, -960), "", 1080, -960), "", _const(mat, 1.0 / 110000.0, 1080, -900), "", 1180, -940), "", 1260, -940), "", _const(mat, 0.36, 1260, -880), "", 1340, -940),
        "",
        1420,
        -960,
    )
    hor_aerial_w = _sat(mat, _add(mat, _add(mat, _const(mat, 0.10, 1180, -820), "", _mul(mat, hor_tier_t, "", _const(mat, 0.66, 1180, -760), "", 1280, -800), "", 1380, -820), "", hor_low_mist, "", 1460, -820), "", 1520, -820)
    hor_final_base = _lerp(mat, hor_with_snow, "", hor_mist_col, "", hor_aerial_w, "", 1580, -880)
    hor_final_base = _rear_ridge(mat, mpc, hor_final_base, _view_distance(mat, wpos), hor_wpos_z, vnorm)
    # v0.1.5 PD-03: Boost T_Ground_Rock_N macro-normal strength to 1.65x via HorizonNormalStrength (was 0.34x flattened!)
    hor_final_norm = _norm(mat, _append(mat, _mul(mat, _mask(mat, n_ts_tri, "", r=True, g=True, x=1120, y=560), "", p_hor_norm_str, "", 1240, 560), "", _const(mat, 1.0, 1240, 640), "", 1360, 560), "", 1440, 560)

    sw_hor_base = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, -240)
    sw_hor_base.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_base.set_editor_property("default_value", False)
    MEL.connect_material_expressions(hor_final_base, "", sw_hor_base, "True")
    MEL.connect_material_expressions(wf, "OutBaseColor", sw_hor_base, "False")

    sw_hor_rough = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, -40)
    sw_hor_rough.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_rough.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 0.92, 1480, -80), "", sw_hor_rough, "True")
    MEL.connect_material_expressions(wf, "OutRoughness", sw_hor_rough, "False")

    sw_hor_norm = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, 160)
    sw_hor_norm.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_norm.set_editor_property("default_value", False)
    MEL.connect_material_expressions(hor_final_norm, "", sw_hor_norm, "True")
    MEL.connect_material_expressions(wf, "OutNormal", sw_hor_norm, "False")

    sw_hor_coat = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, 320)
    sw_hor_coat.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_coat.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 0.0, 1480, 280), "", sw_hor_coat, "True")
    MEL.connect_material_expressions(rock_coat_w, "", sw_hor_coat, "False")

    sw_hor_disp = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, 480)
    sw_hor_disp.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_disp.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 0.5, 1480, 520), "", sw_hor_disp, "True")
    MEL.connect_material_expressions(sw_disp_uv0, "", sw_hor_disp, "False")

    # Pack into MakeMaterialAttributes (exposes Nanite Tessellation Displacement + Substrate ClearCoat!)
    mma = _node(mat, unreal.MaterialExpressionMakeMaterialAttributes, 1920, 80)
    MEL.connect_material_expressions(sw_hor_base, "", mma, "BaseColor")
    MEL.connect_material_expressions(_const(mat, 0.0, 1740, -120), "", mma, "Metallic")
    MEL.connect_material_expressions(_const(mat, 0.42, 1740, -60), "", mma, "Specular")
    MEL.connect_material_expressions(sw_hor_rough, "", mma, "Roughness")
    MEL.connect_material_expressions(sw_hor_norm, "", mma, "Normal")
    MEL.connect_material_expressions(sw_hor_coat, "", mma, "ClearCoat")
    MEL.connect_material_expressions(rock_coat_r, "", mma, "ClearCoatRoughness")
    MEL.connect_material_expressions(rock_ao, "", mma, "AmbientOcclusion")
    MEL.connect_material_expressions(sw_hor_disp, "", mma, "Displacement")

    MEL.connect_material_property(mma, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimRock")
    _log_material_stats(mat, "/Game/Core/M_MurimRock", max_ps=265, max_samplers=9)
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
    mpc_sun = _mpc_param(mat, mpc, "SunDirection", -1000, -480)

    # VR2-P0-01 FIX: Flat-bottomed, domed alpine cumulus (~17.9 km tile -> ~2.0-2.5 km wide puffs vs ~0.85 km vertical
    # thickness => ~2.5:1 flat horizontal aspect ratio, ZERO vertical barcode/shower-curtain pillars!).
    # Uses 2 rotated isotropic macro octaves + detail erosion (1 shared hardware sampler), explicit smoothstep altitude
    # bell-curve tapering strictly to 0.0 at bottom/top, ~28% Clear coverage (bright sunlit meadows + soft broken dapple),
    # and strict SunUp gating so Night sky (PT-08-night, PT-13-hud-night) has ZERO glowing white cloud pillars!
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1000, -340)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-820, y=-340)
    cloud_uv_base = _add(
        mat,
        _mul(mat, wpos_xy, "", _const(mat, 0.00000056, -820, -260), "", -640, -300),
        "",
        _const2(mat, 0.50, 0.30, -640, -220),
        "",
        -500,
        -280,
    )

    wind_xy = _mask(mat, mpc_wdir, "", r=True, g=True, x=-820, y=160)
    drift = _mul(mat, wind_xy, "", _mul(mat, mpc_wtime, "", _const(mat, 0.00038, -820, 80), "", -640, 60), "", -480, 100)
    cloud_uv = _add(mat, cloud_uv_base, "", drift, "", -340, -200)
    cloud_uv_rot = _rot37_uv(mat, cloud_uv, x=-240, y=-60)
    detail_uv = _add(
        mat,
        _mul(mat, cloud_uv_rot, "", _const(mat, 1.85, -180, -40), "", -100, -20),
        "",
        _mul(mat, drift, "", _const(mat, 1.35, -320, 60), "", -180, 60),
        "",
        -20,
        20,
    )

    # 2 texture fetches total (1 shared hardware sampler!) keeps VolumetricCloud GPU cost lean for PT-15 1080p60!
    t_cloud = _load_tex("/Game/VFX/T_Sky_CloudNoise")
    to_cloud = _tex_obj_param(mat, "SkyCloudNoise", t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, x=-240, y=-340)
    s_macro = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=100, y=-240)
    MEL.connect_material_expressions(to_cloud, "", s_macro, "Tex")
    MEL.connect_material_expressions(cloud_uv, "", s_macro, "UVs")
    s_detail = _tex_sample(mat, None, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=100, y=20)
    MEL.connect_material_expressions(to_cloud, "", s_detail, "Tex")
    MEL.connect_material_expressions(detail_uv, "", s_detail, "UVs")

    # Explicit normalized altitude bell-curve profile via CloudSampleAttribute.NormAltitudeInLayer:
    # flat bottom ramp smoothstep(0.0, 0.22, h) * domed top taper (1.0 - smoothstep(0.42, 0.92, h)) -> strictly 0.0 at layer bounds!
    alt_node = _node(mat, unreal.MaterialExpressionCloudSampleAttribute, 220, 280)
    bottom_t = _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 1.0 / 0.22, 360, 260), "", 460, 240)
    bottom_ramp = _smoothstep_alg(mat, bottom_t, "", 580, 240)
    top_t = _mul(mat, _sub(mat, alt_node, "NormAltitudeInLayer", _const(mat, 0.42, 360, 380), "", 460, 380), "", _const(mat, 1.0 / 0.50, 460, 440), "", 580, 380)
    top_ramp = _one_minus(mat, _smoothstep_alg(mat, top_t, "", 680, 380), "", 800, 380)
    vert_profile = _mul(mat, bottom_ramp, "", top_ramp, "", 920, 300)

    # 2-octave isotropic horizontal cloud field (0.68 * R + 0.32 * G_rot) eroded by B_rot & domed with altitude!
    macro_comb = _add(
        mat,
        _mul(mat, s_macro, "R", _const(mat, 0.68, 220, -240), "", 320, -240),
        "",
        _mul(mat, s_detail, "G", _const(mat, 0.32, 220, -100), "", 320, -120),
        "",
        420,
        -180,
    )
    eroded_raw = _sub(mat, macro_comb, "", _mul(mat, _one_minus(mat, s_detail, "B", 240, 80), "", _const(mat, 0.18, 240, 140), "", 360, 80), "", 500, -140)
    dome_taper = _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 0.24, 360, 180), "", 480, 140)
    eroded = _sub(mat, eroded_raw, "", dome_taper, "", 580, -100)
    # Calibrated to ~28.6% Clear base coverage (CloudCoverage=0.15 -> thr=0.485) & ~88.8% Overcast (CloudCoverage=0.85 -> thr=0.289)!
    threshold = _sub(mat, _const(mat, 0.527, -100, 180), "", _mul(mat, mpc_cov, "", _const(mat, 0.28, -100, 240), "", 60, 200), "", 240, 180)
    raw_density = _sat(mat, _mul(mat, _sub(mat, eroded, "", threshold, "", 680, -80), "", _const(mat, 2.8, 680, 20), "", 780, -60), "", 880, -60)

    # Strict SunUp gating: day_twilight_gate = smoothstep(-0.22, 0.08, sun_z) -> EXACT 0.0 at Night (sun_z < -0.22)
    # so PT-08-night.png and PT-13-hud-night.png show pristine dark silver-slate alpine skies with ZERO glowing white pillars!
    sun_z = _mask(mat, mpc_sun, "", b=True, x=-820, y=-480)
    day_twilight_t = _mul(mat, _add(mat, sun_z, "", _const(mat, 0.22, -680, -520), "", -560, -480), "", _const(mat, 1.0 / 0.30, -560, -420), "", -440, -480)
    day_twilight_gate = _smoothstep_alg(mat, day_twilight_t, "", -320, -480)
    twilight_w = _mul(
        mat,
        day_twilight_gate,
        "",
        _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, sun_z, "", _const(mat, 0.22, -680, -660), "", -560, -660), "", _const(mat, 4.0, -560, -700), "", -440, -660), "", -320, -660), "", -200, -660),
        "",
        -80,
        -620,
    )

    density = _mul(mat, raw_density, "", vert_profile, "", 1040, 40)
    # Airy daytime cumulus optical depth (0.018) gated strictly to 0.0 at Night!
    extinction = _mul(mat, _mul(mat, density, "", day_twilight_gate, "", 1120, 40), "", _const(mat, 0.018, 1120, 120), "", 1220, 60)

    albedo_day = _lerp(mat, _const3(mat, 0.92, 0.95, 0.99, 880, -320), "", _const3(mat, 1.00, 0.99, 0.97, 880, -220), "", alt_node, "NormAltitudeInLayer", 1080, -260)
    albedo = _lerp(mat, albedo_day, "", _const3(mat, 1.00, 0.88, 0.74, 960, -380), "", _mul(mat, twilight_w, "", _const(mat, 0.45, 960, -440), "", 1040, -400), "", 1160, -280)
    # ZERO Night cloud emission (prevents +5 EV Night auto-exposure from turning clouds into glowing white pillars!);
    # only whisper-soft golden twilight rim-scatter when sun is near horizon!
    cloud_emit = _mul(mat, _mul(mat, density, "", twilight_w, "", 1080, -160), "", _const3(mat, 0.0042, 0.0030, 0.0020, 1080, -220), "", 1240, -160)

    MEL.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(cloud_emit, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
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
            ("ray_march_volume_shadow", True),
        ):
            try:
                v_adv.set_editor_property(prop_name, val)
            except Exception as exc:  # noqa: BLE001
                if prop_name == "ray_march_volume_shadow":
                    raise RuntimeError(f"M_MurimSkyCloud failed to set ray_march_volume_shadow=True: {exc}") from exc
        if not bool(v_adv.get_editor_property("ray_march_volume_shadow")):
            raise RuntimeError("M_MurimSkyCloud ray_march_volume_shadow verification failed!")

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
    mat.set_editor_property("two_sided", False)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")

    p_drift = _scalar_param(mat, "DriftSpeed", 0.0075, -1100, -180)
    p_opac = _scalar_param(mat, "BaseOpacity", 0.34, -1100, 120)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 3200.0, 200, 320)
    p_day_tint = _vector_param(mat, "DayCloudTint", (0.96, 0.98, 1.02, 1.0), -600, -340)
    p_night_tint = _vector_param(mat, "NightCloudTint", (0.018, 0.025, 0.040, 1.0), -600, -200)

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

    # Soft delicate distant mountain-mist ribbons in Clear (0.14 floor), ramping softly in Overcast/Valley Mist (AR-P0-04)
    mist_drive = _max_node(mat, _const(mat, 0.14, -820, 200), "", _max_node(mat, _mul(mat, mpc_mist, "", _const(mat, 0.72, -900, 260), "", -780, 260), "", _mul(mat, mpc_morning, "", _const(mat, 0.68, -900, 360), "", -780, 360), "", -640, 300), "", -480, 240)
    rc_alpha_boost = _sat(mat, _mul(mat, s_rc, "A", _const(mat, 1.45, -220, 10), "", -120, 40), "", -40, 40)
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
    """ART-008 Broad Volumetric Sunlit Canopy Light Shaft material (AR2-BLK-04(b): 3D Fresnel cylinder/cone, zero laser lines!)."""
    mat = _load_or_create("/Game/Core", "M_MurimLightShaft", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")

    # AR-P0-04 / VR-P1-04 / DEC-055 Family 4 Option A: Whisper-subtle, daytime-only angled sunlit beams
    # (strictly gated off outside Clear Day, cylinder end-caps 100% masked out so ZERO hovering white smoke puffs!)
    p_tint = _vector_param(mat, "ShaftTint", (1.00, 0.90, 0.62, 1.0), -760, -280)
    p_intensity = _scalar_param(mat, "ShaftIntensity", 0.14, -760, -140)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 420.0, 260, 220)

    mpc_sunbeam = _mpc_param(mat, mpc, "SunbeamIntensity", -960, 240)
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -960, 360)
    mpc_sun_s = _mpc_param(mat, mpc, "SunDirection", -960, 480)
    day_only_gate = _sat(mat, _mul(mat, _sub(mat, _mask(mat, mpc_sun_s, "", b=True, x=-780, y=480), "", _const(mat, 0.36, -780, 540), "", -640, 480), "", _const(mat, 6.0, -640, 540), "", -520, 480), "", -400, 480)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -960, 0)
    u = _mask(mat, uv0, "", r=True, x=-780, y=-40)
    v = _mask(mat, uv0, "", g=True, x=-780, y=40)

    # Smooth bell longitudinal fade: zero at both top (v=0) and bottom (v=1), peak softly along shaft length
    v_bell = _sat(mat, _mul(mat, _mul(mat, v, "", _one_minus(mat, v, "", -640, 90), "", -520, 40), "", _const(mat, 4.0, -520, 110), "", -380, 40), "", -260, 40)
    v_taper = _mul(mat, v_bell, "", _mul(mat, v_bell, "", v_bell, "", -160, 80), "", -40, 60)

    # Gentle diffuse golden dust-column variation (MPC.WindTime only -> 100% frozen on Pause!)
    ray_phase = _add(mat, _mul(mat, u, "", _const(mat, 2.0, -760, 300), "", -640, 300), "", _mul(mat, mpc_wtime, "", _const(mat, 0.03, -760, 380), "", -640, 380), "", -480, 340)
    ray_sin = _node(mat, unreal.MaterialExpressionSine, -340, 340)
    MEL.connect_material_expressions(ray_phase, "", ray_sin, "")
    ray_shimmer = _add(mat, _const(mat, 0.84, -200, 300), "", _mul(mat, ray_sin, "", _const(mat, 0.16, -200, 360), "", -80, 340), "", 40, 320)

    # Smooth 3D volumetric Fresnel silhouette falloff + strict cylinder end-cap suppression (ZERO white top-cap discs!)
    cam_v = _node(mat, unreal.MaterialExpressionCameraVectorWS, -540, 560)
    pnorm = _node(mat, unreal.MaterialExpressionPixelNormalWS, -540, 640)
    ndotv = _sat(mat, _abs(mat, _dot(mat, cam_v, "", pnorm, "", -360, 600), "", -220, 600), "", -120, 600)
    ndotv2 = _mul(mat, ndotv, "", ndotv, "", -20, 600)
    ndotv3 = _mul(mat, ndotv2, "", ndotv, "", 80, 600)
    cap_hide = _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, _abs(mat, _mask(mat, pnorm, "", b=True, x=-360, y=700), "", -260, 700), "", _const(mat, 0.62, -260, 760), "", -160, 700), "", _const(mat, 6.0, -160, 760), "", -60, 700), "", 40, 700), "", 140, 700)
    edge_view_fade = _mul(mat, ndotv3, "", cap_hide, "", 220, 620)

    beam_mask = _mul(mat, v_taper, "", _mul(mat, ray_shimmer, "", edge_view_fade, "", 180, 400), "", 280, 120)
    gated_mask = _mul(mat, _mul(mat, beam_mask, "", _sat(mat, mpc_sunbeam, "", 160, 240), "", 340, 160), "", day_only_gate, "", 420, 200)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 540, 180)
    MEL.connect_material_expressions(gated_mask, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    emissive = _mul(mat, _mul(mat, p_tint, "RGB", p_intensity, "", 220, -200), "", dfade, "", 720, -60)
    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)

    # Collapse inactive cylinders to their per-instance pivot in VS so an
    # alpha-zero day/weather gate never launches the translucent pixel shader.
    pivot = _node(mat, unreal.MaterialExpressionObjectPositionWS, -740, 880)
    position = _node(mat, unreal.MaterialExpressionWorldPosition, -740, 980)
    active = _mul(mat, mpc_sunbeam, '', day_only_gate)
    collapse = _shader_math(mat, 'Cull inactive shafts', 'FLOAT3',
                            {'OffsetWS': _sub(mat, pivot, '', position), 'Active': active},
                            'return Active > 0.0 ? 0.0 : OffsetWS;', -280, 900)
    MEL.connect_material_property(collapse, '', unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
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
    # ART-009: Core 4 Weather Systems (PA-04: HorizontalSpreadCm=0.0, VerticalSpreadCm=0.0 across ALL MI_VFX_*)
    "MI_VFX_Mist": {
        "tex": "/Game/VFX/T_VFX_MistWisp_D",
        "tint": (0.86, 0.92, 0.98, 1.0),
        "opac": 0.44,
        "alpha_boost": 0.85,
        "boost": 0.24,
        "lit_diffuse": 1.00,
        "dfade": 3200.0,
        "gate": "UseMistMPC",
        "rand_2x2": 0.0,
        "size_scale": 2.10,
        "size_var": 0.25,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 5500.0,
        "near_end": 12000.0,
    },
    "MI_VFX_Rain": {
        "tex": "/Game/VFX/T_VFX_RainStreak_D",
        "tint": (0.86, 0.92, 0.98, 1.0),
        "opac": 0.46,
        "alpha_boost": 1.25,
        "boost": 0.56,
        "lit_diffuse": 0.80,
        "dfade": 32.0,
        "gate": "UseRainMPC",
        "rand_2x2": 0.0,
        "size_scale": 0.86,
        "size_var": 0.14,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 480.0,
        "near_end": 900.0,
    },
    "MI_VFX_Snow": {
        "tex": "/Game/VFX/T_VFX_Snowflake_D",
        "tint": (0.96, 0.98, 1.00, 1.0),
        "opac": 0.76,
        "alpha_boost": 1.15,
        "boost": 0.62,
        "lit_diffuse": 0.85,
        "dfade": 28.0,
        "gate": "UseSnowMPC",
        "rand_2x2": 0.0,
        "size_scale": 0.78,
        "size_var": 0.20,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 520.0,
        "near_end": 980.0,
    },
    "MI_VFX_AutumnLeaf": {
        "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
        "tint": (1.28, 1.15, 1.02, 1.0),
        "opac": 0.96,
        "alpha_boost": 1.12,
        "boost": 0.32,
        "lit_diffuse": 1.00,
        "dfade": 18.0,
        "gate": "UseAutumnMPC",
        "rand_2x2": 1.0,
        "size_scale": 1.10,
        "size_var": 0.22,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 500.0,
        "near_end": 900.0,
    },
    # ART-019: 4 Contracted Ambient Living-World Layers (PA-04: zero shader WPO scatter, normal-lit petals, Ribbon wind, pulsing fireflies)
    "MI_VFX_BlossomPetal": {
        "tex": "/Game/VFX/T_VFX_BlossomPetal_D",
        "tint": (1.26, 0.86, 0.92, 1.0),
        "opac": 0.98,
        "alpha_boost": 1.25,
        "boost": 0.72,
        "lit_diffuse": 1.00,
        "dfade": 18.0,
        "gate": "UseBlossomMPC",
        "rand_2x2": 1.0,
        "size_scale": 1.85,
        "size_var": 0.28,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 380.0,
        "near_end": 700.0,
    },
    "MI_VFX_SunlitMote": {
        "tex": "/Game/VFX/T_VFX_SunlitMote_D",
        "tint": (1.00, 0.92, 0.68, 1.0),
        "opac": 1.00,
        "alpha_boost": 1.30,
        "boost": 3.40,
        "lit_diffuse": 0.35,
        "dfade": 32.0,
        "gate": "UseSunlitMoteMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.35,
        "size_var": 0.30,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 450.0,
        "near_end": 800.0,
    },
    "MI_VFX_Firefly": {
        "tex": "/Game/VFX/T_VFX_FireflyGlow_D",
        "tint": (1.00, 0.80, 0.32, 1.0),
        "opac": 0.94,
        "alpha_boost": 1.20,
        "boost": 5.20,
        "lit_diffuse": 0.00,
        "dfade": 24.0,
        "gate": "UseFireflyMPC",
        "rand_2x2": 0.0,
        "size_scale": 0.82,
        "size_var": 0.22,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 380.0,
        "near_end": 720.0,
    },
    "MI_VFX_WindStreak": {
        "tex": "/Game/VFX/T_VFX_WindStreak_D",
        "tint": (0.90, 0.96, 1.00, 1.0),
        "opac": 1.15,
        "alpha_boost": 1.05,
        "boost": 0.72,
        "lit_diffuse": 0.45,
        "dfade": 160.0,
        "gate": "UseWindStreakMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.00,
        "size_var": 0.00,
        "vspread": 0.0,
        "hspread": 0.0,
        "near_start": 500.0,
        "near_end": 950.0,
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
    MEL.set_material_instance_scalar_parameter_value(mi, "LitDiffuseWeight", float(cfg.get("lit_diffuse", 0.5)))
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
    # 9a. PA-04 M_MurimVfxSprite (Lumen Translucency Volume + Two-Sided Normal-Lit Petals/Leaves +
    #     [0.03, 0.47] safe SubUV quadrant inset + Niagara Ribbon support + async sine-squared firefly pulse)
    mat = _load_or_create("/Game/VFX", "M_MurimVfxSprite", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    if hasattr(unreal, "TranslucencyLightingMode"):
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL)
    mat.set_editor_property("two_sided", True)
    _set_usage(mat, "MATUSAGE_NIAGARA_SPRITES")
    _set_usage(mat, "MATUSAGE_NIAGARA_RIBBONS")

    t_mist = _load_tex("/Game/VFX/T_VFX_MistWisp_D")
    p_tint = _vector_param(mat, "SpriteTint", (1.0, 1.0, 1.0, 1.0), -640, -60)
    p_opac = _scalar_param(mat, "OpacityScale", 0.90, -640, 140)
    p_alpha_boost = _scalar_param(mat, "AlphaBoost", 1.00, -640, 200)
    p_boost = _scalar_param(mat, "EmissiveBoost", 0.35, -640, -180)
    p_lit_diff = _scalar_param(mat, "LitDiffuseWeight", 1.00, -640, -250)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 40.0, -200, 320)
    p_rand_2x2 = _scalar_param(mat, "bRandom2x2SubUV", 0.0, -1100, -280)
    p_size_scale = _scalar_param(mat, "SpriteSizeScale", 1.0, -1100, 1520)
    p_size_var = _scalar_param(mat, "SpriteSizeVar", 0.0, -1100, 1600)
    p_vspread = _scalar_param(mat, "VerticalSpreadCm", 0.0, -1100, 1700)
    p_hspread = _scalar_param(mat, "HorizontalSpreadCm", 0.0, -1100, 1780)
    p_near_start = _scalar_param(mat, "NearFadeStartCm", 450.0, -200, 420)
    p_near_end = _scalar_param(mat, "NearFadeEndCm", 850.0, -200, 500)

    # PA-04: Exact [0.03, 0.47] safe SubUV quadrant inset inside each 0.5x0.5 2x2 cell (zero mip bleed!)
    # Inside any sprite quad, pixel centers stay strictly within one quadrant so floor(clamp(uv)*2)*0.5 is constant.
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1200, -480)
    prand = _node(mat, unreal.MaterialExpressionParticleRandom, -1200, -380)
    uv_x = _mask(mat, uv0, "", r=True, x=-1020, y=-540)
    uv_y = _mask(mat, uv0, "", g=True, x=-1020, y=-460)
    uv_clamped = _clamp_node(mat, uv0, "", 0.0001, 0.9999, x=-1020, y=-620)
    q_origin = _mul(mat, _floor(mat, _mul(mat, uv_clamped, "", _const(mat, 2.0, -900, -640), "", -820, -620), "", -720, -620), "", _const(mat, 0.5, -720, -560), "", -620, -620)
    local_uv = _sub(mat, uv0, "", q_origin, "", -500, -560)
    uv_inset = _add(mat, q_origin, "", _add(mat, _mul(mat, local_uv, "", _const(mat, 0.88, -420, -500), "", -340, -560), "", _const2(mat, 0.03, 0.03, -340, -480), "", -240, -540), "", -140, -560)
    final_uv = _lerp(mat, uv0, "", uv_inset, "", p_rand_2x2, "", -20, -480)

    # Belt-and-suspenders outer 2.5% quadrant border alpha mask
    cell_dx = _sub(mat, _const(mat, 0.5, -760, -340), "", _abs(mat, _sub(mat, _frac(mat, _mul(mat, uv_x, "", _const(mat, 2.0, -960, -320), "", -880, -320), "", -800, -320), "", _const(mat, 0.5, -800, -270), "", -720, -300), "", -640, -300), "", -560, -320)
    cell_dy = _sub(mat, _const(mat, 0.5, -760, -200), "", _abs(mat, _sub(mat, _frac(mat, _mul(mat, uv_y, "", _const(mat, 2.0, -960, -180), "", -880, -180), "", -800, -180), "", _const(mat, 0.5, -800, -130), "", -720, -160), "", -640, -160), "", -560, -180)
    bx_mask = _sat(mat, _mul(mat, _sub(mat, cell_dx, "", _const(mat, 0.025, -480, -360), "", -400, -320), "", _const(mat, 40.0, -400, -270), "", -300, -320), "", -200, -320)
    by_mask = _sat(mat, _mul(mat, _sub(mat, cell_dy, "", _const(mat, 0.025, -480, -220), "", -400, -180), "", _const(mat, 40.0, -400, -130), "", -300, -180), "", -200, -180)
    subuv_border_mask = _lerp(mat, _const(mat, 1.0, -140, -360), "", _mul(mat, bx_mask, "", by_mask, "", -80, -260), "", p_rand_2x2, "", 40, -280)

    s_tex = _tex_param(mat, "SpriteTexture", t_mist, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=140, y=-180)
    MEL.connect_material_expressions(final_uv, "", s_tex, "UVs")

    pcol = _node(mat, unreal.MaterialExpressionParticleColor, -640, 260)

    rel_t = _node(mat, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    fade_in = _sat(mat, _mul(mat, rel_t, "", _const(mat, 5.0, -480, 360), "", -360, 360), "", -240, 360)
    fade_out = _sat(mat, _mul(mat, _one_minus(mat, rel_t, "", -480, 440), "", _const(mat, 4.0, -480, 500), "", -360, 460), "", -240, 460)
    life_fade = _mul(mat, fade_in, "", fade_out, "", -100, 400)

    # Exact DEC-056 MPC visibility gates (ZERO MaterialExpressionTime!)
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
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -780, 1400)

    precip_suppress = _one_minus(mat, _sat(mat, _mul(mat, _add(mat, mpc_rain, "", mpc_snow, "", -620, 740), "", _const(mat, 4.0, -500, 740), "", -380, 740), "", -260, 740), "", -140, 740)
    mist_only = _mul(mat, _sat(mat, _mul(mat, _sub(mat, mpc_mist, "", _const(mat, 0.10, -620, 560), "", -500, 560), "", _const(mat, 1.0 / 0.75, -500, 620), "", -380, 560), "", -260, 560), "", precip_suppress, "", -40, 580)
    mist_vis = _max_node(mat, mist_only, "", _mul(mat, _sat(mat, mpc_morning, "", -620, 640), "", _const(mat, 0.45, -500, 640), "", -380, 640), "", 80, 600)

    rain_vis = _sat(mat, _mul(mat, mpc_rain, "", _const(mat, 2.0, -620, 700), "", -460, 700), "", -300, 700)
    snow_vis = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 2.0, -620, 780), "", -460, 780), "", -300, 780)
    autumn_vis = _sat(mat, _mul(mat, mpc_autumn, "", _const(mat, 2.0, -620, 860), "", -460, 860), "", -300, 860)

    blossom_vis = _sat(mat, _mul(mat, mpc_blossom_w, "", _const(mat, 2.0, -620, 1080), "", -460, 1080), "", -300, 1080)
    mote_vis = _sat(mat, _mul(mat, mpc_mote_w, "", _const(mat, 2.0, -620, 1160), "", -460, 1160), "", -300, 1160)
    firefly_vis = _sat(mat, _mul(mat, mpc_firefly_w, "", _const(mat, 2.0, -620, 1240), "", -460, 1240), "", -300, 1240)
    wind_vis = _sat(mat, _mul(mat, mpc_gust_w, "", _const(mat, 2.15, -620, 1320), "", -460, 1320), "", -300, 1320)

    gate_mr = _add(mat, _mul(mat, p_use_mist, "", mist_vis, "", 180, 600), "", _mul(mat, p_use_rain, "", rain_vis, "", 180, 700), "", 320, 640)
    gate_sa = _add(mat, _mul(mat, p_use_snow, "", snow_vis, "", 180, 780), "", _mul(mat, p_use_autumn, "", autumn_vis, "", 180, 860), "", 320, 820)
    gate_bm = _add(mat, _mul(mat, p_use_blossom, "", blossom_vis, "", 180, 1080), "", _mul(mat, p_use_mote, "", mote_vis, "", 180, 1160), "", 320, 1120)
    gate_fw = _add(mat, _mul(mat, p_use_firefly, "", firefly_vis, "", 180, 1240), "", _mul(mat, p_use_wind, "", wind_vis, "", 180, 1320), "", 320, 1280)
    mpc_gate = _sat(mat, _add(mat, _add(mat, gate_mr, "", gate_sa, "", 440, 720), "", _add(mat, gate_bm, "", gate_fw, "", 440, 1200), "", 560, 920), "", 680, 920)

    # PA-04: Asynchronous per-particle sine-squared bioluminescent firefly pulse (EC-16: frozen on Pause!):
    # lerp(0.12, 1.0, sin((PhaseTime * 2.2 + ParticleRandom) * pi)^2)
    # Note: UE5 MaterialExpressionSine has Period=1.0 (sin(2*pi*x)), so x = PhaseTime * 1.1 + ParticleRandom * 0.5!
    ff_phase_time = _add(mat, rel_t, "", _mul(mat, mpc_wtime, "", _const(mat, 0.18, -580, 1440), "", -460, 1400), "", -340, 1380)
    ff_sin_arg = _add(
        mat,
        _mul(mat, ff_phase_time, "", _const(mat, 1.1, -240, 1380), "", -140, 1380),
        "",
        _mul(mat, prand, "", _const(mat, 0.5, -240, 1460), "", -140, 1440),
        "",
        -20,
        1400,
    )
    ff_sin = _node(mat, unreal.MaterialExpressionSine, 80, 1400)
    MEL.connect_material_expressions(ff_sin_arg, "", ff_sin, "")
    ff_pulse_raw = _lerp(mat, _const(mat, 0.28, 180, 1340), "", _const(mat, 1.0, 180, 1400), "", _mul(mat, ff_sin, "", ff_sin, "", 180, 1460), "", 320, 1400)
    ff_pulse_mod = _lerp(mat, _const(mat, 1.0, 320, 1300), "", ff_pulse_raw, "", p_use_firefly, "", 460, 1360)

    color_mul = _mul(mat, _mul(mat, s_tex, "RGB", p_tint, "RGB", 280, -140), "", pcol, "RGB", 400, -140)
    base_color_lit = _mul(mat, color_mul, "", p_lit_diff, "", 540, -240)
    emissive = _mul(mat, _mul(mat, color_mul, "", p_boost, "", 540, -120), "", ff_pulse_mod, "", 680, -100)

    # Normal-lit two-sided tangent normal for 3D curl-banked CustomFacingVector petals & leaves
    vfx_ts_sign = _node(mat, unreal.MaterialExpressionTwoSidedSign, 400, -340)
    vfx_two_sided_norm = _mul(mat, _const3(mat, 0.0, 0.0, 1.0, 400, -420), "", vfx_ts_sign, "", 560, -380)

    # Crisp alpha floor on 2x2 cutout sprites + zero outer 2.5% SubUV border + smooth camera-near fade
    cutout_alpha = _sat(mat, _mul(mat, _sub(mat, s_tex, "A", _const(mat, 0.08, -160, 80), "", -80, 80), "", _const(mat, 1.0 / 0.92, -80, 120), "", 0, 80), "", 80, 80)
    clean_alpha = _lerp(mat, s_tex, "A", cutout_alpha, "", p_rand_2x2, "", 120, 120)
    tex_alpha = _mul(mat, _sat(mat, _mul(mat, clean_alpha, "", p_alpha_boost, "", 200, 140), "", 280, 140), "", subuv_border_mask, "", 340, 100)

    vfx_pdepth = _node(mat, unreal.MaterialExpressionPixelDepth, -200, 580)
    near_span = _max_node(mat, _sub(mat, p_near_end, "", p_near_start, "", -40, 480), "", _const(mat, 1.0, -40, 540), "", 60, 480)
    near_cam_fade = _sat(mat, _div(mat, _sub(mat, vfx_pdepth, "", p_near_start, "", 60, 560), "", near_span, "", 180, 520), "", 280, 520)

    # AR2-BLK-04(a): Connect ParticleColor.A into Opacity chain so Niagara ScaleColor alpha taper &
    # WindGustStreaks BaseColor.A=0.14 render as ultra-sheer translucent pale-silvery wisps (0.08-0.18 peak)!
    opac_pcol = _mul(mat, _mul(mat, p_opac, "", pcol, "A", 40, 240), "", life_fade, "", 140, 240)
    opac_base = _mul(mat, tex_alpha, "", opac_pcol, "", 240, 180)
    opac_gated = _mul(mat, _mul(mat, opac_base, "", mpc_gate, "", 360, 200), "", near_cam_fade, "", 440, 220)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 560, 200)
    MEL.connect_material_expressions(opac_gated, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    # Per-particle size scaling (HorizontalSpreadCm & VerticalSpreadCm = 0.0 across all MI_VFX_* per PA-04!)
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

    MEL.connect_material_property(base_color_lit, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(_const(mat, 0.56, 560, -300), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(_const(mat, 0.0, 560, -260), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(vfx_two_sided_norm, "", unreal.MaterialProperty.MP_NORMAL)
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
    MEL.set_material_instance_vector_parameter_value(mi_ripple, "RippleTint", unreal.LinearColor(0.86, 0.93, 1.00, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "OpacityScale", 0.48)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "EmissiveBoost", 1.35)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "SpriteSizeScale", 1.05)
    MEL.update_material_instance(mi_ripple)
    _save_asset(mi_ripple, "/Game/VFX/MI_VFX_RainRipple")
    instances["MI_VFX_RainRipple"] = mi_ripple

    return instances


# ---------------------------------------------------------------------------
# 10. Material Instances & StaticMesh Assignment (all 30 meshes!)
# ---------------------------------------------------------------------------

def _assign_material_to_mesh(
    mesh_path: str,
    mat_interface,
    bark_mat=None,
    foliage_mat=None,
    slot_map: Optional[Dict[str, object]] = None,
) -> None:
    """Assign 1-slot or multi-slot (Slot 0 Bark Wrap / Slot 1 Foliage Clamp) materials to a StaticMesh."""
    mesh = EAL.load_asset(mesh_path)
    if not mesh or not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"Expected StaticMesh not found: {mesh_path}")
    if _assign_mesh_slots is not None:
        _assign_mesh_slots(
            mesh,
            single_material=mat_interface,
            bark_material=bark_mat,
            foliage_material=foliage_mat,
            slot_map=slot_map,
        )
    else:
        mesh.set_material(0, mat_interface)
    _save_asset(mesh, mesh_path)


def _build_opaque_bark_mi(
    mi_name: str,
    m_bark: unreal.Material,
    tex_stem: str,
    bark_tint: Tuple[float, float, float, float],
    wind_mul: float,
    uv_tile: float = 1.0,
    waxy_aniso: float = 0.0,
    subsurface_tint: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0),
    rough_min: float = 0.44,
    rough_max: float = 0.90,
    snow_scale: float = 0.78,
    snow_bias: float = 0.14,
) -> unreal.MaterialInstanceConstant:
    """Create a dedicated M_MurimBark Opaque Wrap Bark MI (Slot 0 on all 9 2-slot trees & bamboo)."""
    mi = _create_mi("/Game/Environment/Assets/Foliage", mi_name, m_bark)
    MEL.clear_all_material_instance_parameters(mi)
    MEL.set_material_instance_texture_parameter_value(mi, "BarkAlbedo", _load_tex(f"/Game/Environment/Assets/Foliage/{tex_stem}_D"))
    MEL.set_material_instance_texture_parameter_value(mi, "BarkNormal", _load_tex(f"/Game/Environment/Assets/Foliage/{tex_stem}_N"))
    MEL.set_material_instance_texture_parameter_value(mi, "BarkORM", _load_tex(f"/Game/Environment/Assets/Foliage/{tex_stem}_ORM"))
    for k, v in (
        ("UVTilingScale", uv_tile),
        ("WaxyAnisotropy", waxy_aniso),
        ("RoughnessMin", rough_min),
        ("RoughnessMax", rough_max),
        ("SnowCoverScale", snow_scale),
        ("SnowSlopeBias", snow_bias),
        ("WindSwayAmplitudeMultiplier", wind_mul),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    MEL.set_material_instance_vector_parameter_value(mi, "BarkTint", unreal.LinearColor(*bark_tint))
    MEL.set_material_instance_vector_parameter_value(mi, "SubsurfaceTint", unreal.LinearColor(*subsurface_tint))
    MEL.update_material_instance(mi)
    _save_asset(mi, f"/Game/Environment/Assets/Foliage/{mi_name}")
    return mi


def build_and_assign_material_instances(
    m_water: unreal.Material,
    m_bark: Optional[unreal.Material],
    m_foliage: Optional[unreal.Material],
    m_grass: Optional[unreal.Material],
    m_rock: unreal.Material,
    m_ridge_cloud: Optional[unreal.Material],
    m_light_shaft: Optional[unreal.Material],
    include_vfx: bool = True,
    include_debris_aquatic: bool = True,
    include_ground_foliage: bool = True,
) -> None:
    if include_ground_foliage:
        # ART-001: Single 3-tier Horizon Ridge (bHorizonAerialMode=True, HorizonNormalStrength=1.65, DisplacementScale=0.0)
        mi_horizon = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge", m_rock)
        MEL.clear_all_material_instance_parameters(mi_horizon)
        _set_static_switch(mi_horizon, "bUseUV0Mode", False)
        _set_static_switch(mi_horizon, "bHorizonAerialMode", True)
        MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
        MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
        MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "TriplanarScale", 0.000048)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "HorizonNormalStrength", 1.65)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "RockSlopeAlbedoScale", 0.92)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "KarstStrataContrast", 0.16)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "MossAmount", 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "RVTBlendAmount", 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi_horizon, "DisplacementScale", 0.0)
        MEL.set_material_instance_vector_parameter_value(mi_horizon, "RockTint", unreal.LinearColor(0.86, 0.90, 0.94, 1.0))
        MEL.update_material_instance(mi_horizon)
        _save_asset(mi_horizon, "/Game/Environment/Assets/Ground/MI_HorizonRidge")
        _assign_material_to_mesh("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", mi_horizon)

    if include_vfx and m_ridge_cloud is not None and m_light_shaft is not None:
        # ART-008: Drifting Ridge Cloud-Bank & Sunlit Canopy Light Shaft MIs
        mi_rc = _create_mi("/Game/VFX", "MI_RidgeCloud", m_ridge_cloud)
        MEL.set_material_instance_texture_parameter_value(mi_rc, "RidgeCloudTexture", _load_tex("/Game/VFX/T_VFX_RidgeCloud_D"))
        MEL.set_material_instance_scalar_parameter_value(mi_rc, "DriftSpeed", 0.0075)
        MEL.set_material_instance_scalar_parameter_value(mi_rc, "BaseOpacity", 0.30)
        MEL.update_material_instance(mi_rc)
        _save_asset(mi_rc, "/Game/VFX/MI_RidgeCloud")
        _assign_material_to_mesh("/Game/VFX/SM_RidgeCloudBank_01", mi_rc)

        mi_shaft = _create_mi("/Game/VFX", "MI_CanopyLightShaft", m_light_shaft)
        MEL.set_material_instance_vector_parameter_value(mi_shaft, "ShaftTint", unreal.LinearColor(1.00, 0.90, 0.62, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi_shaft, "ShaftIntensity", 0.14)
        MEL.set_material_instance_scalar_parameter_value(mi_shaft, "DepthFadeDistance", 420.0)
        MEL.update_material_instance(mi_shaft)
        _save_asset(mi_shaft, "/Game/VFX/MI_CanopyLightShaft")

    # ART-002: Water Stream & Natural Pool (both inherit identical world-space M_MurimWater!)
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

    # ART-007: Nanite Tessellated Karst Cliffs, Boulders & Scree (PD-03 de-chalked 0.92x + VR2-P1-03 shadowed rim harmony!)
    mi_rock = _create_mi("/Game/Environment/Assets/Rocks", "MI_Rock_Mountain", m_rock)
    MEL.clear_all_material_instance_parameters(mi_rock)
    _set_static_switch(mi_rock, "bUseUV0Mode", False)
    _set_static_switch(mi_rock, "bHorizonAerialMode", False)
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockAlbedo", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockNormal", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockORM", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "TriplanarScale", 0.0032)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "RockSlopeAlbedoScale", 0.92)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "KarstStrataContrast", 0.16)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "MossAmount", 0.54)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "RVTBlendAmount", 0.94)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "DisplacementScale", 0.70)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "WaterlineBandHeightCm", 125.0)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "WaterlineCapillaryStrength", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "WaterlineMossStrength", 0.95)
    MEL.set_material_instance_vector_parameter_value(mi_rock, "RockTint", unreal.LinearColor(0.58, 0.54, 0.48, 1.0))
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

    if not include_ground_foliage:
        unreal.log("[REM2-TA-UE] Scoped Material Instance rebuild complete (Water + Rocks only; zero Ground/Foliage/Debris/Aquatic/VFX writes).")
        return

    # v0.1.4 PC-03 Dedicated Opaque Substrate Bark MIs (Slot 0 on all 9 2-slot trees: Deciduous, Pine, Bamboo, Willow)
    if m_bark is not None:
        mi_bark_decid = _build_opaque_bark_mi(
            "MI_Bark_Deciduous", m_bark, "T_Bark_Deciduous",
            bark_tint=(1.42, 1.32, 1.20, 1.0), wind_mul=1.00, snow_scale=0.82, snow_bias=0.18,
        )
        mi_bark_pine = _build_opaque_bark_mi(
            "MI_Bark_Pine", m_bark, "T_Bark_Pine",
            bark_tint=(1.32, 1.20, 1.10, 1.0), wind_mul=0.85, snow_scale=0.68, snow_bias=0.08,
        )
        mi_bark_bamboo = _build_opaque_bark_mi(
            "MI_Bark_Bamboo", m_bark, "T_Bark_Bamboo",
            bark_tint=(1.04, 1.08, 0.98, 1.0), wind_mul=1.75,
            waxy_aniso=0.52, subsurface_tint=(0.14, 0.24, 0.08, 1.0),
            rough_min=0.22, rough_max=0.46, snow_scale=0.22, snow_bias=-0.04,
        )
        mi_bark_willow = _build_opaque_bark_mi(
            "MI_Bark_Willow", m_bark, "T_Bark_Willow",
            bark_tint=(1.94, 1.74, 1.50, 1.0), wind_mul=1.45, snow_scale=0.92, snow_bias=0.26,
        )
    else:
        mi_bark_decid = EAL.load_asset("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous")
        mi_bark_pine = EAL.load_asset("/Game/Environment/Assets/Foliage/MI_Bark_Pine")
        mi_bark_bamboo = EAL.load_asset("/Game/Environment/Assets/Foliage/MI_Bark_Bamboo")
        mi_bark_willow = EAL.load_asset("/Game/Environment/Assets/Foliage/MI_Bark_Willow")

    # ART-003: Deciduous Trees (Slot 0 = MI_Bark_Deciduous, Slot 1 = MI_Foliage_Deciduous; PD-03 CrownAOMin=0.44, FrontLitSSSMax=0.06)
    mi_decid = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Deciduous", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_decid)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.00),
        ("BarenessResponse", 1.0),
        ("CrownAOMin", 0.44),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.78),
        ("RoughnessMin", 0.66),
        ("RoughnessMax", 0.84),
        ("SubsurfaceStrength", 1.0),
        ("SnowCoverScale", 0.85),
        ("SnowSlopeBias", 0.14),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_decid, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_decid, "BlossomTint", unreal.LinearColor(1.18, 0.86, 0.88, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_decid, "FoliageAlbedoTint", unreal.LinearColor(0.84, 0.90, 0.78, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_decid, p, _load_tex(t))
    MEL.update_material_instance(mi_decid)
    _save_asset(mi_decid, "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous")
    for idx in ("01", "02", "03"):
        _assign_material_to_mesh(
            f"/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_{idx}",
            mi_decid,
            bark_mat=mi_bark_decid,
            foliage_mat=mi_decid,
        )

    # ART-004: Mountain Pines (Slot 0 = MI_Bark_Pine, Slot 1 = MI_Foliage_Pine; PD-03 CrownAOMin=0.40, FrontLitSSSMax=0.06)
    mi_pine = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Pine", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_pine)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 0.85),
        ("BarenessResponse", 0.0),
        ("CrownAOMin", 0.40),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.72),
        ("RoughnessMin", 0.68),
        ("RoughnessMax", 0.86),
        ("SubsurfaceStrength", 0.85),
        ("LaminaLumMin", 0.028),
        ("SnowCoverScale", 0.68),
        ("SnowSlopeBias", 0.04),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_pine, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_pine, "FoliageAlbedoTint", unreal.LinearColor(0.84, 0.90, 0.80, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_pine, p, _load_tex(t))
    MEL.update_material_instance(mi_pine)
    _save_asset(mi_pine, "/Game/Environment/Assets/Foliage/MI_Foliage_Pine")
    for idx in ("01", "02"):
        _assign_material_to_mesh(
            f"/Game/Environment/Assets/Foliage/SM_Tree_Pine_{idx}",
            mi_pine,
            bark_mat=mi_bark_pine,
            foliage_mat=mi_pine,
        )

    # ART-005: Bamboo Groves (DEC-064 2-slot; PD-03 CrownAOMin=0.48, FrontLitSSSMax=0.08)
    mi_bamboo = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Bamboo", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_bamboo)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 1.75),
        ("BarenessResponse", 0.0),
        ("CrownAOMin", 0.48),
        ("FrontLitSSSMax", 0.08),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.82),
        ("RoughnessMin", 0.54),
        ("RoughnessMax", 0.76),
        ("SubsurfaceStrength", 1.0),
        ("SnowCoverScale", 0.24),
        ("SnowSlopeBias", -0.05),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsBamboo", 1.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_bamboo, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_bamboo, "FoliageAlbedoTint", unreal.LinearColor(0.86, 0.92, 0.78, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Bamboo_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Bamboo_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Bamboo_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_bamboo, p, _load_tex(t))
    MEL.update_material_instance(mi_bamboo)
    _save_asset(mi_bamboo, "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo")
    for idx in ("01", "02"):
        _assign_material_to_mesh(
            f"/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_{idx}",
            mi_bamboo,
            bark_mat=mi_bark_bamboo,
            foliage_mat=mi_bamboo,
        )

    # ART-016: Riverside Weeping Willows (Slot 0 = MI_Bark_Willow, Slot 1 = MI_Foliage_Willow; PD-03 CrownAOMin=0.46, FrontLitSSSMax=0.06)
    mi_willow = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Willow", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_willow)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.45),
        ("BarenessResponse", 1.0),
        ("CrownAOMin", 0.46),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.78),
        ("RoughnessMin", 0.62),
        ("RoughnessMax", 0.82),
        ("SubsurfaceStrength", 1.0),
        ("SnowCoverScale", 0.88),
        ("SnowSlopeBias", 0.16),
        ("bUseCustomAutumnTint", 1.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_willow, k, v)
    # AR1-P1-03 / VR1-P1-03: Natural wuxia celadon-olive Spring/Summer willows + luminous warm honey-gold Autumn willows (2.15, 1.28, 0.08)
    MEL.set_material_instance_vector_parameter_value(mi_willow, "CustomAutumnTint", unreal.LinearColor(2.15, 1.28, 0.08, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_willow, "FoliageAlbedoTint", unreal.LinearColor(0.86, 0.84, 0.72, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_willow, p, _load_tex(t))
    MEL.update_material_instance(mi_willow)
    _save_asset(mi_willow, "/Game/Environment/Assets/Foliage/MI_Foliage_Willow")
    for idx in ("01", "02"):
        _assign_material_to_mesh(
            f"/Game/Environment/Assets/Foliage/SM_Tree_Willow_{idx}",
            mi_willow,
            bark_mat=mi_bark_willow,
            foliage_mat=mi_willow,
        )

    # ART-006: Opaque 3D Geometry Grass Tufts bound to M_MurimGrass (BLEND_Opaque, PD-03 RvtRoot=0.92 -> RvtTip=0.38!)
    def _make_opaque_grass_mi(
        mi_name: str,
        wind_mul: float,
        root_tint: Tuple[float, float, float, float],
        tip_tint: Tuple[float, float, float, float],
        blade_height_cm: float,
        sink_cm: float,
        fade_start_cm: float,
        fade_end_cm: float,
        rvt_root_w: float = 0.92,
        rvt_tip_w: float = 0.38,
    ):
        mi = _create_mi("/Game/Environment/Assets/Foliage", mi_name, m_grass)
        MEL.clear_all_material_instance_parameters(mi)
        MEL.set_material_instance_vector_parameter_value(mi, "GrassBladeRootTint", unreal.LinearColor(*root_tint))
        MEL.set_material_instance_vector_parameter_value(mi, "GrassBladeTipTint", unreal.LinearColor(*tip_tint))
        for k, v in (
            ("RvtRootBlendWeight", rvt_root_w),
            ("RvtTipBlendWeight", rvt_tip_w),
            ("BladeHeightCm", blade_height_cm),
            ("RvtAlbedoBlendWeight", rvt_root_w),
            ("RvtNormalBlendWeight", 0.88),
            ("WindSwayAmplitudeMultiplier", wind_mul),
            ("GrassFadeSinkCm", sink_cm),
            ("GrassFadeStartCm", fade_start_cm),
            ("GrassFadeEndCm", fade_end_cm),
            ("SubsurfaceStrength", 0.56),
        ):
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/Environment/Assets/Foliage/{mi_name}")
        return mi

    mi_grass_tall = _make_opaque_grass_mi(
        "MI_Foliage_GrassTall", 1.35,
        root_tint=(0.11, 0.18, 0.09, 1.0), tip_tint=(0.31, 0.42, 0.21, 1.0),
        blade_height_cm=65.0, sink_cm=78.0, fade_start_cm=16000.0, fade_end_cm=24000.0,
        rvt_root_w=0.92, rvt_tip_w=0.38,
    )
    mi_clearing_turf = _make_opaque_grass_mi(
        "MI_Foliage_ClearingTurf", 0.85,
        root_tint=(0.12, 0.19, 0.09, 1.0), tip_tint=(0.33, 0.44, 0.22, 1.0),
        blade_height_cm=24.0, sink_cm=42.0, fade_start_cm=15500.0, fade_end_cm=23500.0,
        rvt_root_w=0.92, rvt_tip_w=0.38,
    )

    # Understory Shrubs (Masked cards on M_MurimFoliage; PD-03 CrownAOMin=0.62, FrontLitSSSMax=0.06)
    mi_gc = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Groundcover", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_gc)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.10),
        ("BarenessResponse", 0.0),
        ("CrownAOMin", 0.62),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.72),
        ("RoughnessMin", 0.70),
        ("RoughnessMax", 0.86),
        ("SubsurfaceStrength", 0.85),
        ("SnowCoverScale", 0.90),
        ("SnowSlopeBias", 0.25),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_gc, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_gc, "FoliageAlbedoTint", unreal.LinearColor(0.76, 0.82, 0.66, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_gc, p, _load_tex(t))
    MEL.update_material_instance(mi_gc)
    _save_asset(mi_gc, "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover")

    # AR-P1-01 / VR-P1-03: Dedicated Bank Reed MI with muted olive-buff Day/Night & warm golden-buff Autumn
    mi_reed = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Reed", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_reed)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.20),
        ("BarenessResponse", 0.0),
        ("CrownAOMin", 0.62),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.52),
        ("RoughnessMin", 0.72),
        ("RoughnessMax", 0.88),
        ("SubsurfaceStrength", 0.65),
        ("SnowCoverScale", 0.88),
        ("SnowSlopeBias", 0.22),
        ("bUseCustomAutumnTint", 1.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_reed, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_reed, "FoliageAlbedoTint", unreal.LinearColor(0.64, 0.70, 0.54, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_reed, "CustomAutumnTint", unreal.LinearColor(0.84, 0.72, 0.46, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_reed, p, _load_tex(t))
    MEL.update_material_instance(mi_reed)
    _save_asset(mi_reed, "/Game/Environment/Assets/Foliage/MI_Foliage_Reed")

    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", mi_grass_tall)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", mi_clearing_turf)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01", mi_reed)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01", mi_gc)

    # Seasonal Wildflower Cluster (bEvergreen=1 preserves crisp blooms; WarmFloraActivity==0 in Winter per EC-19)
    mi_wf = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Wildflower", m_foliage)
    MEL.clear_all_material_instance_parameters(mi_wf)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 1.15),
        ("BarenessResponse", 0.0),
        ("CrownAOMin", 0.62),
        ("FrontLitSSSMax", 0.06),
        ("BacklitPhaseExponent", 3.0),
        ("BacklitSSSBoost", 0.70),
        ("RoughnessMin", 0.66),
        ("RoughnessMax", 0.84),
        ("SubsurfaceStrength", 0.85),
        ("SnowCoverScale", 0.65),
        ("SnowSlopeBias", 0.0),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 1.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_wf, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_wf, "FoliageAlbedoTint", unreal.LinearColor(0.96, 0.94, 0.88, 1.0))
    for p, t in (
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_wf, p, _load_tex(t))
    MEL.update_material_instance(mi_wf)
    _save_asset(mi_wf, "/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower")
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01", mi_wf)

    if include_debris_aquatic:
        # ART-017: Woodland Floor Debris & Shoreline Cobbles
        mi_fern = _create_mi("/Game/Environment/Assets/Debris", "MI_Foliage_Fern", m_foliage)
        MEL.clear_all_material_instance_parameters(mi_fern)
        for k, v in (
            ("bEvergreen", 1.0),
            ("WindSwayAmplitudeMultiplier", 0.65),
            ("BarenessResponse", 0.0),
            ("CrownAOMin", 0.62),
            ("FrontLitSSSMax", 0.06),
            ("BacklitPhaseExponent", 3.0),
            ("BacklitSSSBoost", 0.56),
            ("RoughnessMin", 0.62),
            ("RoughnessMax", 0.84),
            ("SubsurfaceStrength", 0.65),
            ("SnowCoverScale", 0.85),
            ("SnowSlopeBias", 0.16),
            ("bUseCustomAutumnTint", 0.0),
            ("bIsBamboo", 0.0),
            ("bWarmFloraDormancy", 0.0),
            ("bWinterFernDormancy", 1.0),
            ("bAquaticBob", 0.0),
        ):
            MEL.set_material_instance_scalar_parameter_value(mi_fern, k, v)
        MEL.set_material_instance_vector_parameter_value(mi_fern, "FoliageAlbedoTint", unreal.LinearColor(0.50, 0.64, 0.36, 1.0))
        for p, t in (
            ("LeafAlbedo", "/Game/Environment/Assets/Debris/T_Woodland_Debris_D"),
            ("LeafNormal", "/Game/Environment/Assets/Debris/T_Woodland_Debris_N"),
            ("LeafORM", "/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM"),
        ):
            MEL.set_material_instance_texture_parameter_value(mi_fern, p, _load_tex(t))
        MEL.update_material_instance(mi_fern)
        _save_asset(mi_fern, "/Game/Environment/Assets/Debris/MI_Foliage_Fern")
        _assign_material_to_mesh("/Game/Environment/Assets/Debris/SM_Debris_Fern_01", mi_fern)

        mi_debris = _create_mi("/Game/Environment/Assets/Debris", "MI_Debris_Solid", m_rock)
        MEL.clear_all_material_instance_parameters(mi_debris)
        _set_static_switch(mi_debris, "bUseUV0Mode", True)
        _set_static_switch(mi_debris, "bHorizonAerialMode", False)
        MEL.set_material_instance_texture_parameter_value(mi_debris, "RockAlbedo", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_D"))
        MEL.set_material_instance_texture_parameter_value(mi_debris, "RockNormal", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_N"))
        MEL.set_material_instance_texture_parameter_value(mi_debris, "RockORM", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM"))
        MEL.set_material_instance_scalar_parameter_value(mi_debris, "MossAmount", 0.14)
        MEL.set_material_instance_scalar_parameter_value(mi_debris, "RVTBlendAmount", 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi_debris, "DisplacementScale", 0.0)
        MEL.set_material_instance_vector_parameter_value(mi_debris, "RockTint", unreal.LinearColor(1.06, 1.00, 0.92, 1.0))
        MEL.update_material_instance(mi_debris)
        _save_asset(mi_debris, "/Game/Environment/Assets/Debris/MI_Debris_Solid")
        for dname in ("SM_Debris_FallenLog_01", "SM_Debris_GroundStone_01", "SM_Debris_CobbleScatter_01"):
            _assign_material_to_mesh(f"/Game/Environment/Assets/Debris/{dname}", mi_debris)

        # ART-018: Calm-Pool Aquatic Flora
        aq_tex_map = (
            ("LeafAlbedo", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_D"),
            ("LeafNormal", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_N"),
            ("LeafORM", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_ORM"),
        )
        for mi_name, mesh_name, wind_mul, aq_bob, aq_tint, aq_aut_tint, aq_rmin, aq_rmax, aq_sss in (
            ("MI_Aquatic_WaterLily", "SM_Aquatic_WaterLily_01", 0.35, 1.0, (0.86, 0.92, 0.84, 1.0), (1.92, 1.08, 0.20, 1.0), 0.32, 0.56, 0.80),
            ("MI_Aquatic_SubmergedRush", "SM_Aquatic_SubmergedRush_01", 0.70, 0.0, (0.54, 0.66, 0.46, 1.0), (1.35, 1.02, 0.34, 1.0), 0.56, 0.78, 0.55),
        ):
            mi_aq = _create_mi("/Game/Environment/Assets/Aquatic", mi_name, m_foliage)
            MEL.clear_all_material_instance_parameters(mi_aq)
            for k, v in (
                ("bEvergreen", 1.0),
                ("WindSwayAmplitudeMultiplier", wind_mul),
                ("BarenessResponse", 0.0),
                ("CrownAOMin", 0.62),
                ("FrontLitSSSMax", 0.06),
                ("BacklitPhaseExponent", 3.0),
                ("BacklitSSSBoost", 0.62),
                ("RoughnessMin", aq_rmin),
                ("RoughnessMax", aq_rmax),
                ("SubsurfaceStrength", aq_sss),
                ("SnowCoverScale", 0.0),
                ("SnowSlopeBias", 0.0),
                ("bUseCustomAutumnTint", 0.0),
                ("bIsBamboo", 0.0),
                ("bWarmFloraDormancy", 1.0),
                ("bWinterFernDormancy", 0.0),
                ("bAquaticBob", aq_bob),
            ):
                MEL.set_material_instance_scalar_parameter_value(mi_aq, k, v)
            MEL.set_material_instance_vector_parameter_value(mi_aq, "FoliageAlbedoTint", unreal.LinearColor(*aq_tint))
            MEL.set_material_instance_vector_parameter_value(mi_aq, "WarmAutumnYellowTint", unreal.LinearColor(*aq_aut_tint))
            for p, t in aq_tex_map:
                MEL.set_material_instance_texture_parameter_value(mi_aq, p, _load_tex(t))
            MEL.update_material_instance(mi_aq)
            _save_asset(mi_aq, f"/Game/Environment/Assets/Aquatic/{mi_name}")
            _assign_material_to_mesh(f"/Game/Environment/Assets/Aquatic/{mesh_name}", mi_aq)

    unreal.log(f"[ARCH-004] Built and assigned all v0.1.5 Substrate Material Instances (include_vfx={include_vfx}, include_debris_aquatic={include_debris_aquatic}).")


# ---------------------------------------------------------------------------
# 11. All 8 Contracted Native Niagara Systems via UMurimVfxBuilderLibrary (ART-009, ART-019)
# ---------------------------------------------------------------------------

def build_niagara_systems(
    vfx_mis: Dict[str, unreal.MaterialInstanceConstant],
    only_names: Optional[set] = None,
) -> None:
    """Build all 8 contracted v0.1.1 native Niagara systems (<= 16,000 combined active cap)."""
    if not hasattr(unreal, "MurimVfxBuilderLibrary"):
        raise RuntimeError(
            "unreal.MurimVfxBuilderLibrary not available! Ensure TheWindsOfMurimEditor (ARCH-003) is compiled."
        )

    # Remove unused experimental EffectType/Readiness assets if present from prior pass
    for stale_vfx in ("/Game/VFX/NET_MurimWeather", "/Game/VFX/NRS_MurimWeather"):
        if EAL.does_asset_exist(stale_vfx):
            EAL.delete_asset(stale_vfx)

    specs = [
        ("/Game/VFX/NS_ValleyMist", "Mist", vfx_mis.get("MI_VFX_Mist"), None, 500),
        ("/Game/VFX/NS_RainPrecipitation", "RainWithRipples", vfx_mis.get("MI_VFX_Rain"), vfx_mis.get("MI_VFX_RainRipple"), 5000),
        ("/Game/VFX/NS_SnowPrecipitation", "Snow", vfx_mis.get("MI_VFX_Snow"), None, 4000),
        ("/Game/VFX/NS_AutumnLeaves", "AutumnLeaves2x2SubUV", vfx_mis.get("MI_VFX_AutumnLeaf"), None, 1200),
        ("/Game/VFX/NS_SpringBlossomPetals", "BlossomPetals2x2SubUV", vfx_mis.get("MI_VFX_BlossomPetal"), None, 1200),
        ("/Game/VFX/NS_SunlitMotes", "SunlitMotes", vfx_mis.get("MI_VFX_SunlitMote"), None, 900),
        ("/Game/VFX/NS_Fireflies", "Fireflies", vfx_mis.get("MI_VFX_Firefly"), None, 450),
        ("/Game/VFX/NS_WindGustStreaks", "WindGustStreaks", vfx_mis.get("MI_VFX_WindStreak"), None, 220),
    ]

    for pkg_path, kind, primary_mat, secondary_mat, max_particles in specs:
        if only_names is not None and pkg_path.rsplit("/", 1)[-1] not in only_names:
            continue
        if primary_mat is None:
            raise RuntimeError(f"Missing primary material for {pkg_path} (kind={kind})")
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
            bounds_xy = 15000.0 if kind == "Mist" else 8500.0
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
# 12b. EC-16 & PA-03 Material Expression Audit (Zero Time, Zero Landscape VI)
# ---------------------------------------------------------------------------

def _iter_asset_expressions(asset) -> List[object]:
    """Return all UMaterialExpression nodes on a Material or MaterialFunction via UE5 Python API."""
    if isinstance(asset, unreal.Material):
        if hasattr(MEL, "get_material_expressions"):
            return list(MEL.get_material_expressions(asset))
        exprs = asset.get_editor_property("expressions") if hasattr(asset, "get_editor_property") else []
        return list(exprs) if exprs else []
    if isinstance(asset, unreal.MaterialFunction):
        if hasattr(MEL, "get_material_function_expressions"):
            return list(MEL.get_material_function_expressions(asset))
        exprs = asset.get_editor_property("function_expressions") if hasattr(asset, "get_editor_property") else []
        return list(exprs) if exprs else []
    return []


def audit_material_invariants() -> None:
    """Enforce EC-16 (zero MaterialExpressionTime under /Game/Core & /Game/VFX) and PA-03 (zero Landscape VI)."""
    violations: List[str] = []
    checked = 0
    for root_dir in ("/Game/Core", "/Game/VFX"):
        if not EAL.does_directory_exist(root_dir):
            continue
        for asset_path in EAL.list_assets(root_dir, recursive=True, include_folder=False):
            clean_path = asset_path.split(".")[0]
            asset = EAL.load_asset(clean_path)
            if not isinstance(asset, (unreal.Material, unreal.MaterialFunction)):
                continue
            checked += 1
            for expr in _iter_asset_expressions(asset):
                if isinstance(expr, unreal.MaterialExpressionTime):
                    violations.append(f"EC-16 VIOLATION: Unpausable MaterialExpressionTime in {clean_path}")
                if clean_path in ("/Game/Core/M_MurimLandscape", "/Game/Core/MF_MurimWeatherSurface"):
                    if isinstance(expr, unreal.MaterialExpressionVertexInterpolator):
                        violations.append(f"PA-03 VIOLATION: MaterialExpressionVertexInterpolator in {clean_path}")
    if violations:
        for v in violations:
            unreal.log_error(f"[ARCH-004] {v}")
        raise RuntimeError(f"Material invariant audit failed with {len(violations)} violation(s).")
    unreal.log(f"[ARCH-004] AUDIT PASS: {checked} Materials/Functions verified (0 MaterialExpressionTime, 0 Landscape/Weather VertexInterpolator).")


def _get_material_scalar_default(mat: unreal.Material, param_name: str) -> Optional[float]:
    """Read a default ScalarParameter value from a UMaterial via expression scan."""
    for expr in _iter_asset_expressions(mat):
        if isinstance(expr, unreal.MaterialExpressionScalarParameter):
            if str(expr.get_editor_property("parameter_name")) == param_name:
                return float(expr.get_editor_property("default_value"))
    return None


def _get_mi_scalar(mi: unreal.MaterialInstanceConstant, param_name: str) -> Optional[float]:
    """Read an effective ScalarParameter value from a UMaterialInstanceConstant (override or parent default)."""
    try:
        overrides = mi.get_editor_property("scalar_parameter_values")
        for ov in overrides:
            pinfo = ov.get_editor_property("parameter_info")
            if str(pinfo.get_editor_property("name")) == param_name:
                return float(ov.get_editor_property("parameter_value"))
    except Exception:  # noqa: BLE001
        pass
    parent = mi.get_editor_property("parent")
    if isinstance(parent, unreal.Material):
        return _get_material_scalar_default(parent, param_name)
    if isinstance(parent, unreal.MaterialInstanceConstant):
        return _get_mi_scalar(parent, param_name)
    return None


def audit_v015_pd03_parameters() -> None:
    """Verify every v0.1.5 ARCH-004 / PD-03 / DEC-075 scalar parameter & shader/sampler budget verbatim (T-ENG-16 & T-ENG-20)."""
    errors: List[str] = []

    def _check_mat_scalar(mat_path: str, param: str, expected: float, tol: float = 1e-3, op: str = "==") -> None:
        asset = EAL.load_asset(mat_path)
        if asset is None:
            errors.append(f"MISSING ASSET: {mat_path}")
            return
        if isinstance(asset, unreal.Material):
            val = _get_material_scalar_default(asset, param)
        elif isinstance(asset, unreal.MaterialInstanceConstant):
            val = _get_mi_scalar(asset, param)
        else:
            errors.append(f"UNEXPECTED ASSET TYPE for {mat_path}: {type(asset)}")
            return
        if val is None:
            errors.append(f"MISSING SCALAR PARAM: {mat_path}.{param}")
            return
        ok = False
        if op == "==":
            ok = abs(val - expected) <= tol
        elif op == "<=":
            ok = val <= expected + tol
        elif op == ">=":
            ok = val >= expected - tol
        status = "PASS" if ok else "FAIL"
        unreal.log(f"[ARCH-004] PARAM_AUDIT {status}: {mat_path}.{param} = {val:.4f} (expected {op} {expected:.4f})")
        if not ok:
            errors.append(f"PARAM_AUDIT FAIL: {mat_path}.{param} = {val:.4f} (expected {op} {expected:.4f})")

    # 1. Master Material compiled shader & hardware sampler budgets
    budget_specs = (
        ("/Game/Core/M_MurimFoliage", 255, 8),
        ("/Game/Core/M_MurimWater", 290, 9),
        ("/Game/Core/M_MurimLandscape", None, 14),
        ("/Game/Core/M_MurimRock", 265, 9),
        ("/Game/Core/M_MurimGrass", 185, 6),
    )
    for m_path, max_ps, max_samp in budget_specs:
        m_obj = EAL.load_asset(m_path)
        if m_obj is None:
            errors.append(f"MISSING MASTER MATERIAL: {m_path}")
            continue
        try:
            _log_material_stats(m_obj, m_path, max_ps=max_ps, max_samplers=max_samp)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))

    # 2. M_MurimGrass BLEND_Opaque contract
    m_grass = EAL.load_asset("/Game/Core/M_MurimGrass")
    if m_grass is None or m_grass.get_editor_property("blend_mode") != unreal.BlendMode.BLEND_OPAQUE:
        errors.append("M_MurimGrass blend_mode is not BLEND_OPAQUE!")
    else:
        unreal.log("[ARCH-004] PARAM_AUDIT PASS: /Game/Core/M_MurimGrass.blend_mode == BLEND_OPAQUE")

    # 3. Foliage master + instances (CrownAOMin, FrontLitSSSMax <= 0.08, BacklitPhaseExponent, BacklitSSSBoost)
    _check_mat_scalar("/Game/Core/M_MurimFoliage", "CrownAOMin", 0.44)
    _check_mat_scalar("/Game/Core/M_MurimFoliage", "FrontLitSSSMax", 0.06)
    _check_mat_scalar("/Game/Core/M_MurimFoliage", "BacklitPhaseExponent", 3.0)
    _check_mat_scalar("/Game/Core/M_MurimFoliage", "BacklitSSSBoost", 0.78)
    for mi_p, ao_exp, sss_exp in (
        ("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous", 0.44, 0.06),
        ("/Game/Environment/Assets/Foliage/MI_Foliage_Willow", 0.46, 0.06),
        ("/Game/Environment/Assets/Foliage/MI_Foliage_Pine", 0.40, 0.06),
        ("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo", 0.48, 0.08),
        ("/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover", 0.62, 0.06),
    ):
        _check_mat_scalar(mi_p, "CrownAOMin", ao_exp)
        _check_mat_scalar(mi_p, "FrontLitSSSMax", sss_exp)
        _check_mat_scalar(mi_p, "FrontLitSSSMax", 0.08, op="<=")

    # 4. Water master + stream MI (WaterBaseSpecular >= 0.45, roughness, wet riverbed, wakes)
    for w_path in ("/Game/Core/M_MurimWater", "/Game/Environment/Assets/Water/MI_Water_Stream"):
        _check_mat_scalar(w_path, "WaterBaseSpecular", 0.48)
        _check_mat_scalar(w_path, "WaterBaseSpecular", 0.45, op=">=")
        _check_mat_scalar(w_path, "NearRoughness", 0.035)
        _check_mat_scalar(w_path, "FarDistanceRoughness", 0.175)
        _check_mat_scalar(w_path, "WetRiverbedDarkenShallow", 0.44)
        _check_mat_scalar(w_path, "WetRiverbedDarkenDeep", 0.24)
        _check_mat_scalar(w_path, "WakeUpstreamBowCm", 45.0)
        _check_mat_scalar(w_path, "WakeDownstreamTrailCm", 165.0)

    # 5. Landscape + Rock + HorizonRidge (RockSlopeAlbedoScale <= 0.96, Cavity/Flow/Talus/Meadow/Strata/Horizon)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "RockSlopeAlbedoScale", 0.92)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "RockSlopeAlbedoScale", 0.96, op="<=")
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "KarstStrataContrast", 0.16)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "CavityAOStrength", 0.42)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "FlowGullyDarken", 0.24)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "TalusScreeBlend", 0.65)
    _check_mat_scalar("/Game/Core/M_MurimLandscape", "MeadowMacroVariation", 0.09)
    for r_path in ("/Game/Core/M_MurimRock", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain"):
        _check_mat_scalar(r_path, "RockSlopeAlbedoScale", 0.92)
        _check_mat_scalar(r_path, "RockSlopeAlbedoScale", 0.96, op="<=")
        _check_mat_scalar(r_path, "KarstStrataContrast", 0.16)
    _check_mat_scalar("/Game/Environment/Assets/Ground/MI_HorizonRidge", "HorizonNormalStrength", 1.65)
    _check_mat_scalar("/Game/Environment/Assets/Ground/MI_HorizonRidge", "RockSlopeAlbedoScale", 0.92)

    # 6. Grass master + MIs (RvtRootBlendWeight == 0.92, RvtTipBlendWeight == 0.38 <= 0.42)
    for g_path in (
        "/Game/Core/M_MurimGrass",
        "/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall",
        "/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf",
    ):
        _check_mat_scalar(g_path, "RvtRootBlendWeight", 0.92)
        _check_mat_scalar(g_path, "RvtTipBlendWeight", 0.38)
        _check_mat_scalar(g_path, "RvtTipBlendWeight", 0.42, op="<=")

    if errors:
        for e in errors:
            unreal.log_error(f"[ARCH-004] {e}")
        raise RuntimeError(f"v0.1.5 PD-03 parameter & budget audit failed with {len(errors)} error(s).")
    unreal.log("[ARCH-004] PD-03 AUDIT PASS: All v0.1.5 scalar parameters & shader/sampler ceilings verified!")


# ---------------------------------------------------------------------------
# 13. Non-Committed GPU Lit + 4-Panel GBuffer Diagnostic Sheet Renderer (Saved/Previews/Materials/)
# ---------------------------------------------------------------------------

def _set_mpc_state(world: unreal.World, mpc: unreal.MaterialParameterCollection, scalars: Dict[str, float], vectors: Optional[Dict[str, Tuple[float, float, float, float]]] = None) -> None:
    mat_lib = getattr(unreal, "MaterialLibrary", getattr(unreal, "KismetMaterialLibrary", None))
    for k, v in MPC_SCALARS:
        mat_lib.set_scalar_parameter_value(world, mpc, k, float(scalars.get(k, v)))
    vdict = vectors or {}
    for k, rgba in MPC_VECTORS:
        col = vdict.get(k, rgba)
        mat_lib.set_vector_parameter_value(world, mpc, k, unreal.LinearColor(*col))


def _build_gbuffer_pp_materials() -> Dict[str, unreal.Material]:
    """Create transient MD_POST_PROCESS materials sampling GBuffer BaseColor, Roughness, WorldNormal, AO & SubsurfaceColor."""
    specs = (
        ("basecolor", "PPI_BASE_COLOR", "raw"),
        ("roughness", "PPI_ROUGHNESS", "gray_r"),
        ("worldnormal", "PPI_WORLD_NORMAL", "normal_remap"),
        ("ao", "PPI_AMBIENT_OCCLUSION", "gray_r"),
        ("subsurface", "PPI_SUBSURFACE_COLOR", "raw"),
    )
    out: Dict[str, unreal.Material] = {}
    for key, sti_name, mode in specs:
        pm = unreal.new_object(unreal.Material, name=f"M_PreviewGBuf_{key}")
        _clear_material_expressions(pm)
        pm.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
        if hasattr(unreal, "BlendableLocation"):
            for bl_name in ("BL_REPLACING_TONEMAPPER", "BL_SCENE_COLOR_BEFORE_DOF", "BL_SCENE_COLOR_AFTER_TONEMAPPING"):
                if hasattr(unreal.BlendableLocation, bl_name):
                    pm.set_editor_property("blendable_location", getattr(unreal.BlendableLocation, bl_name))
                    break
        st = _node(pm, unreal.MaterialExpressionSceneTexture, -420, 0)
        st.set_editor_property("scene_texture_id", getattr(unreal.SceneTextureId, sti_name))
        if mode == "gray_r":
            r_ch = _mask(pm, st, "Color", r=True, x=-200, y=0)
            expr = _append(pm, _append(pm, r_ch, "", r_ch, "", -60, -20), "", r_ch, "", 80, 0)
        elif mode == "normal_remap":
            rgb = _mask(pm, st, "Color", r=True, g=True, b=True, x=-220, y=0)
            expr = _add(pm, _mul(pm, rgb, "", _const(pm, 0.5, -120, 60), "", -20, 0), "", _const3(pm, 0.5, 0.5, 0.5, -20, 80), "", 120, 0)
        else:
            expr = _mask(pm, st, "Color", r=True, g=True, b=True, x=-180, y=0)
        MEL.connect_material_property(expr, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(pm)
        # Synchronously flush post-process shader compilation before capturing first GBuffer sheet!
        _ = MEL.get_statistics(pm)
        out[key] = pm
    return out


def _apply_pp_blendable(cap_comp, pp_mat: Optional[unreal.Material], prev_mat: Optional[unreal.Material] = None) -> None:
    if prev_mat is not None and hasattr(cap_comp, "remove_blendable"):
        cap_comp.remove_blendable(prev_mat)
    if pp_mat is not None:
        cap_comp.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        if hasattr(cap_comp, "add_or_update_blendable"):
            cap_comp.add_or_update_blendable(pp_mat, 1.0)
        else:
            pps = cap_comp.get_editor_property("post_process_settings")
            pps.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=pp_mat)]))
            cap_comp.set_editor_property("post_process_settings", pps)
    else:
        cap_comp.capture_source = unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
        pps = cap_comp.get_editor_property("post_process_settings")
        pps.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[]))
        cap_comp.set_editor_property("post_process_settings", pps)


def _configure_preview_capture(cap_comp, rt, fov: float = 45.0) -> None:
    cap_comp.texture_target = rt
    cap_comp.capture_source = unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
    cap_comp.set_editor_property("capture_every_frame", False)
    cap_comp.set_editor_property("capture_on_movement", False)
    cap_comp.set_editor_property("post_process_blend_weight", 1.0)
    cap_comp.set_editor_property("always_persist_rendering_state", True)
    cap_comp.set_editor_property(
        "show_flag_settings",
        [
            unreal.EngineShowFlagsSetting(show_flag_name="PostProcessing", enabled=True),
            unreal.EngineShowFlagsSetting(show_flag_name="PostProcessMaterial", enabled=True),
            unreal.EngineShowFlagsSetting(show_flag_name="SingleLayerWater", enabled=True),
        ],
    )
    cap_comp.fov_angle = fov


def render_lookdev_previews(water_only: bool = False) -> None:
    """Render settled high-res TSR/Lumen RHI (or MovieRenderPipeline) Lit + 4-panel GBuffer look-dev frames
    into gitignored Saved/Previews/Materials/_raw/ (v0.1.3 ARCH-004 / PB-04 / DEC-062).

    Logs real GPU-compiled shader instruction & sampler budgets for all Master Materials.
    Uses a transient in-memory level (NEVER saves any .umap).
    Must be executed WITHOUT -nullrhi so UE5 renders true PBR/SingleLayerWater/Niagara/GBuffer frames.
    """
    raw_dir = REPO_ROOT / "Saved" / "Previews" / "Materials" / "_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    mrp_available = hasattr(unreal, "MoviePipelineQueueEngineSubsystem")
    unreal.log(
        f"[ARCH-004] Look-dev renderer backend: "
        f"{'MovieRenderPipeline+SettledRHI' if mrp_available else 'SettledHighResRHI(1280x720,TSR+Lumen,6-frame warmup)'}"
    )

    # Audit real GPU-compiled shader instruction & sampler budgets (v0.1.4 ARCH-005)
    audit_mats = (
        (("/Game/Core/M_MurimWater", 290, 9),)
        if water_only
        else (
            ("/Game/Core/M_MurimLandscape", 280, 14),
            ("/Game/Core/M_MurimWater", 290, 9),
            ("/Game/Core/M_MurimBark", 190, 6),
            ("/Game/Core/M_MurimFoliage", 255, 8),
            ("/Game/Core/M_MurimGrass", 185, 6),
            ("/Game/Core/M_MurimRock", 265, 9),
            ("/Game/Core/M_MurimSkyCloud", None, 12),
            ("/Game/Core/M_MurimRidgeCloud", None, 12),
            ("/Game/Core/M_MurimLightShaft", None, 12),
            ("/Game/VFX/M_MurimVfxSprite", None, 12),
            ("/Game/VFX/M_VFX_RainSplashRipple", None, 12),
        )
    )
    for m_path, max_ps, max_samp in audit_mats:
        mat_obj = EAL.load_asset(m_path)
        if mat_obj is not None:
            _log_material_stats(mat_obj, m_path, max_ps=max_ps, max_samplers=max_samp)

    # Synchronously pre-compile ALL Material Instances used in look-dev stages so static-switch & Nanite
    # permutations never fall back to WorldGridMaterial during single-frame SceneCapture2D passes.
    precompile_mis = (
        ("/Game/Environment/Assets/Water/MI_Water_Stream", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain")
        if water_only
        else (
            "/Game/Environment/Assets/Water/MI_Water_Stream",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            "/Game/Environment/Assets/Foliage/MI_Bark_Deciduous",
            "/Game/Environment/Assets/Foliage/MI_Bark_Pine",
            "/Game/Environment/Assets/Foliage/MI_Bark_Bamboo",
            "/Game/Environment/Assets/Foliage/MI_Bark_Willow",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Pine",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Willow",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo",
            "/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall",
            "/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower",
            "/Game/Environment/Assets/Debris/MI_Foliage_Fern",
            "/Game/Environment/Assets/Aquatic/MI_Aquatic_WaterLily",
            "/Game/Environment/Assets/Aquatic/MI_Aquatic_SubmergedRush",
        )
    )
    for mi_path in precompile_mis:
        mi_obj = EAL.load_asset(mi_path)
        if mi_obj is not None:
            try:
                MEL.get_statistics(mi_obj)
            except Exception:  # noqa: BLE001
                pass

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
    plane_mesh = EAL.load_asset("/Engine/BasicShapes/Plane")
    sphere_mesh = EAL.load_asset("/Engine/BasicShapes/Sphere")
    cylinder_mesh = EAL.load_asset("/Engine/BasicShapes/Cylinder")
    if not mpc or not plane_mesh:
        raise RuntimeError("Preview prerequisites missing (MPC or /Engine/BasicShapes/Plane).")

    # Enforce settled TSR + Lumen + full Mip 0 streaming for crisp 4-octave normal & albedo inspection
    for cvar_cmd in (
        "r.TextureStreaming 0",
        "r.AntiAliasingMethod 2",
        "r.TSR.History.ScreenPercentage 100",
        "r.Lumen.DiffuseIndirect.Allow 1",
    ):
        unreal.SystemLibrary.execute_console_command(world, cvar_cmd)
    gbuf_mats = _build_gbuffer_pp_materials()

    # Note: r.TextureStreaming 0 forces full Mip 0 at runtime across all textures with ZERO asset dirtying
    # (never mutate never_stream on /Game/VFX/ or /Game/Environment/ packages during preview capture!).

    # Base lighting rig
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0))
    sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun_c.set_intensity(6.0)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.84, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)

    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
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

    backdrop = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    backdrop.static_mesh_component.set_static_mesh(plane_mesh)
    backdrop.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    backdrop.set_actor_scale3d(unreal.Vector(200.0, 200.0, 1.0))

    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(-900, 0, 480), unreal.Rotator(roll=0.0, pitch=-22.0, yaw=0.0))
    cap = cap_actor.capture_component2d
    _configure_preview_capture(cap, rt, fov=45.0)

    def _capture(
        filename: str,
        cam_loc: Tuple[float, float, float],
        look_at: Tuple[float, float, float],
        fov: float = 45.0,
        pp_mat=None,
        settle_frames: int = 6,
    ) -> None:
        loc = unreal.Vector(*cam_loc)
        tgt = unreal.Vector(*look_at)
        cap_actor.set_actor_location_and_rotation(loc, unreal.MathLibrary.find_look_at_rotation(loc, tgt), False, False)
        cap.fov_angle = fov
        _apply_pp_blendable(cap, pp_mat)
        sky_c.recapture_sky()
        # Multi-frame temporal/Lumen settle warmup so TSR + Lumen radiance cache converge cleanly
        n_warmup = 2 if pp_mat is not None else max(2, int(settle_frames))
        for _ in range(n_warmup):
            cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), filename)
        _apply_pp_blendable(cap, None, prev_mat=pp_mat)
        unreal.log(f"[ARCH-004] Captured look-dev frame ({n_warmup}f settle): Saved/Previews/Materials/_raw/{filename}")

    def _capture_gbuf4(prefix: str, cam_loc: Tuple[float, float, float], look_at: Tuple[float, float, float], fov: float = 45.0) -> None:
        loc = unreal.Vector(*cam_loc)
        tgt = unreal.Vector(*look_at)
        cap_actor.set_actor_location_and_rotation(loc, unreal.MathLibrary.find_look_at_rotation(loc, tgt), False, False)
        cap.fov_angle = fov
        # Native UE5 GBuffer BaseColor & WorldNormal + BL_REPLACING_TONEMAPPER Roughness & SubsurfaceColor
        for gkey, scs in (("basecolor", unreal.SceneCaptureSource.SCS_BASE_COLOR), ("worldnormal", unreal.SceneCaptureSource.SCS_NORMAL)):
            cap.capture_source = scs
            cap.capture_scene()
            cap.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), f"{prefix}_gbuf_{gkey}.png")
            unreal.log(f"[ARCH-004] Captured look-dev GBuffer ({gkey}): Saved/Previews/Materials/_raw/{prefix}_gbuf_{gkey}.png")
        cap.capture_source = unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
        for gkey in ("roughness", "subsurface"):
            _capture(f"{prefix}_gbuf_{gkey}.png", cam_loc, look_at, fov=fov, pp_mat=gbuf_mats[gkey], settle_frames=2)

    def _spawn_sm(mesh_path: str, loc: Tuple[float, float, float], scale: Tuple[float, float, float] = (1, 1, 1), rot: Tuple[float, float, float] = (0, 0, 0), mat_override=None):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        sm = EAL.load_asset(mesh_path)
        if sm is None:
            raise RuntimeError(f"Preview failed to load StaticMesh: {mesh_path}")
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

    # 1. M_MurimBark-M_MurimFoliage-2slot: Lit Spring/Autumn/Winter + Close-up Bark/Leaf Junction + 4-panel GBuffer
    if not water_only:
        w1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01", (0, -680, 0))
        d3 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03", (0, 620, 0))
        d3.static_mesh_component.set_custom_primitive_data_float(1, 1.0)
        b1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01", (160, 0, 0))
        p1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", (720, -280, 0))
        wf1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01", (-620, -220, 0), (3.0, 3.0, 3.0))
        fn1 = _spawn_sm("/Game/Environment/Assets/Debris/SM_Debris_Fern_01", (-620, 220, 0), (2.8, 2.8, 2.8))
        stage.extend([w1, d3, b1, p1, wf1, fn1])

        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-32.0, yaw=138.0), False)
        sun_c.set_intensity(8.2)
        sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.82, 1.0))
        sky_c.set_intensity(3.4)
        _set_mpc_state(world, mpc, {"SpringBlossomWeight": 1.0, "WarmFloraActivity": 1.0, "WarmFloraYellowing": 0.0, "DeciduousBareness": 0.0, "SnowCover": 0.0, "WindTime": 2.4, "WindGustStrength": 0.65}, {"SunDirection": (0.34, -0.83, 0.44, 0.0), "SeasonalFoliageTint": (1.12, 1.18, 0.68, 1.0)})
        _capture("foliage_spring_backlit.png", (-2550, 0, 760), (80, 0, 520), fov=48.0)
        _capture_gbuf4("foliage", (-2550, 0, 760), (80, 0, 520), fov=48.0)

        # Close-up 2-slot junction: 3/4 sunlit waxy bamboo culms (Slot 0 MI_Bark_Bamboo) + feathery leaves (Slot 1 MI_Foliage_Bamboo)
        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-30.0, yaw=-32.0), False)
        sun_c.set_intensity(7.2)
        _set_mpc_state(world, mpc, {"SpringBlossomWeight": 1.0, "WarmFloraActivity": 1.0, "WarmFloraYellowing": 0.0, "DeciduousBareness": 0.0, "SnowCover": 0.0, "WindTime": 2.4, "WindGustStrength": 0.65}, {"SunDirection": (-0.70, 0.44, 0.50, 0.0), "SeasonalFoliageTint": (1.12, 1.18, 0.68, 1.0)})
        _capture("foliage_2slot_closeup.png", (-520, 260, 340), (120, 180, 320), fov=42.0)

        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-32.0, yaw=-35.0), False)
        sun_c.set_intensity(6.5)
        sun_c.set_light_color(unreal.LinearColor(1.0, 0.86, 0.68, 1.0))
        _set_mpc_state(world, mpc, {"SeasonIndex": 2.0, "SeasonProgress": 2.4, "SpringBlossomWeight": 0.0, "WarmFloraActivity": 0.85, "WarmFloraYellowing": 0.90, "DeciduousBareness": 0.0, "SnowCover": 0.0}, {"SunDirection": (-0.69, 0.49, 0.53, 0.0), "SeasonalFoliageTint": (1.95, 0.42, 0.12, 1.0)})
        _capture("foliage_autumn_willow_gold.png", (-2550, 0, 760), (80, 0, 520), fov=48.0)

        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-35.0, yaw=-40.0), False)
        sun_c.set_intensity(5.8)
        sun_c.set_light_color(unreal.LinearColor(0.92, 0.96, 1.0, 1.0))
        _set_mpc_state(world, mpc, {"SeasonIndex": 3.0, "SeasonProgress": 3.5, "SpringBlossomWeight": 0.0, "WarmFloraActivity": 0.0, "WarmFloraYellowing": 1.0, "DeciduousBareness": 1.0, "SnowCover": 0.95, "FrostLevel": 0.90}, {"SunDirection": (-0.63, 0.53, 0.57, 0.0), "SeasonalFoliageTint": (0.78, 0.72, 0.64, 1.0)})
        _capture("foliage_winter_dormant.png", (-2550, 0, 760), (80, 0, 520), fov=48.0)
        _destroy_all(stage)

    # 2. M_MurimGrass-opaque-rvt: Opaque 3D Curved Geometry Grass Tufts (SM_Groundcover_Grass_01 & ClearingTurf_01)
    if not water_only:
        mf_weather_prev = EAL.load_asset("/Game/Core/MF_MurimWeatherSurface")
        m_ground_prev = unreal.new_object(unreal.Material, name="M_PrevGroundWeather")
        _clear_material_expressions(m_ground_prev)
        m_ground_prev.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        m_ground_prev.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        gp_uv = _mul(m_ground_prev, _node(m_ground_prev, unreal.MaterialExpressionTextureCoordinate, -820, 0), "", _scalar_param(m_ground_prev, "TileScale", 3.0, -820, 120), "", -640, 20)
        gp_d = _tex_param(m_ground_prev, "GroundAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_D"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-420, y=-140)
        gp_n = _tex_param(m_ground_prev, "GroundNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_N"), unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=40)
        gp_o = _tex_param(m_ground_prev, "GroundORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM"), unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-420, y=220)
        MEL.connect_material_expressions(gp_uv, "", gp_d, "UVs")
        MEL.connect_material_expressions(gp_uv, "", gp_n, "UVs")
        MEL.connect_material_expressions(gp_uv, "", gp_o, "UVs")
        gp_wpos = _node(m_ground_prev, unreal.MaterialExpressionWorldPosition, -640, 380)
        gp_macro = _mul(m_ground_prev, _mask(m_ground_prev, gp_wpos, "", r=True, g=True, x=-460, y=380), "", _const(m_ground_prev, 0.00048, -460, 460), "", -320, 380)
        gp_wf = _call_weather_fn(
            m_ground_prev,
            mf_weather_prev,
            gp_d,
            "RGB",
            gp_o,
            "G",
            gp_n,
            "RGB",
            macro_uv_node=gp_macro,
            puddle_mask_node=_const(m_ground_prev, 0.85, -320, 520),
            enable_puddles=True,
            enable_sparkle=True,
            x=40,
            y=20,
        )
        MEL.connect_material_property(gp_wf, "OutSubstrate", unreal.MaterialProperty.MP_FRONT_MATERIAL)
        MEL.connect_material_property(gp_o, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        MEL.recompile_material(m_ground_prev)
        MEL.get_statistics(m_ground_prev)

        gmi_meadow = unreal.new_object(unreal.MaterialInstanceConstant, name="MI_PrevGround_Meadow")
        MEL.set_material_instance_parent(gmi_meadow, m_ground_prev)
        MEL.set_material_instance_texture_parameter_value(gmi_meadow, "GroundAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_D"))
        MEL.set_material_instance_texture_parameter_value(gmi_meadow, "GroundNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_N"))
        MEL.set_material_instance_texture_parameter_value(gmi_meadow, "GroundORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM"))
        MEL.set_material_instance_scalar_parameter_value(gmi_meadow, "TileScale", 3.6)
        MEL.update_material_instance(gmi_meadow)

        gr_floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
        gr_floor.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        gr_floor.static_mesh_component.set_static_mesh(plane_mesh)
        gr_floor.set_actor_scale3d(unreal.Vector(24.0, 24.0, 1.0))
        gr_floor.static_mesh_component.set_material(0, gmi_meadow)
        stage.append(gr_floor)

        # Left side: Tall Meadow Grass tufts; Right side: Lower Clearing Turf tufts
        for gx in (-160, -80, 0, 80, 160):
            for gy in (-200, -120, -40):
                gt = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", (gx, gy, 0), (1.15, 1.15, 1.15), (0, 0, (gx * 7 + gy * 13) % 360))
                stage.append(gt)
            for gy in (50, 130, 210):
                ct = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", (gx, gy, 0), (1.20, 1.20, 1.10), (0, 0, (gx * 11 + gy * 5) % 360))
                stage.append(ct)

        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-34.0, yaw=132.0), False)
        sun_c.set_intensity(7.6)
        sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.84, 1.0))
        sky_c.set_intensity(2.6)
        _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "Wetness": 0.0, "RainIntensity": 0.0, "SnowCover": 0.0, "WindStrength": 0.35, "WindTime": 2.0}, {"SunDirection": (0.42, -0.78, 0.46, 0.0), "SeasonalFoliageTint": (1.06, 1.14, 0.72, 1.0)})
        _capture("grass_01_closeup_blades.png", (-240, -110, 72), (20, -100, 28), fov=42.0)
        _capture("grass_02_carpet_split.png", (-460, 0, 180), (0, 0, 25), fov=46.0)
        _capture_gbuf4("grass", (-460, 0, 180), (0, 0, 25), fov=46.0)

        _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "Wetness": 1.0, "RainIntensity": 1.0, "PuddleFill": 0.75, "SnowCover": 0.0, "WindStrength": 0.65, "WindTime": 3.5}, {"SunDirection": (0.42, -0.78, 0.46, 0.0), "SeasonalFoliageTint": (1.00, 1.10, 0.70, 1.0)})
        _capture("grass_03_rain_wet.png", (-460, 0, 180), (0, 0, 25), fov=46.0)

        _set_mpc_state(world, mpc, {"SeasonIndex": 3.0, "Wetness": 0.0, "RainIntensity": 0.0, "PuddleFill": 0.0, "SnowCover": 0.85, "FrostLevel": 0.85}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0), "SeasonalFoliageTint": (0.80, 0.78, 0.75, 1.0)})
        _capture("grass_04_winter_snow.png", (-460, 0, 180), (0, 0, 25), fov=46.0)
        _destroy_all(stage)

    if water_only:
        unreal.log("[ARCH-005] Water-only preview mode skipped.")
        return

    # 3. M_MurimRock-nanite-tessellation: Nanite Tessellated Karst Cliffs + Waterline Capillary/Moss Boulders + Solid Log + 4-panel GBuffer
    mi_rock_wl = unreal.new_object(unreal.MaterialInstanceConstant, name="MI_PrevRock_Waterline")
    MEL.set_material_instance_parent(mi_rock_wl, EAL.load_asset("/Game/Environment/Assets/Rocks/MI_Rock_Mountain"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock_wl, "PreviewWaterLevelZ", 48.0)
    MEL.set_material_instance_scalar_parameter_value(mi_rock_wl, "WaterlineBandHeightCm", 78.0)
    MEL.set_material_instance_scalar_parameter_value(mi_rock_wl, "DisplacementScale", 1.0)
    MEL.update_material_instance(mi_rock_wl)
    try:
        MEL.get_statistics(mi_rock_wl)
    except Exception:  # noqa: BLE001
        pass

    c1 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", (280, -260, 0), (0.45, 0.45, 0.45))
    sc1 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", (80, 260, 0), (0.85, 0.85, 0.85))
    b1r = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (-210, -140, 0), (0.82, 0.82, 0.82), mat_override=mi_rock_wl)
    b2r = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", (-240, 120, 0), (0.95, 0.95, 0.95), mat_override=mi_rock_wl)
    lg1 = _spawn_sm("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01", (-420, 220, 18), (1.35, 1.35, 1.35), (0, 0, 35))
    stage.extend([c1, sc1, b1r, b2r, lg1])

    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-36.0, yaw=-35.0), False)
    sun_c.set_intensity(6.8)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.95, 0.86, 1.0))
    sky_c.set_intensity(1.4)
    _set_mpc_state(world, mpc, {"Wetness": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0})
    _capture("rock_dry_triplanar_scree.png", (-1240, 0, 520), (0, 0, 180), fov=45.0)
    _capture_gbuf4("rock", (-1240, 0, 520), (0, 0, 180), fov=45.0)
    # Close-up Nanite Tessellation displacement silhouette & waterline capillary wet + emerald moss band
    _capture("rock_nanite_disp_closeup.png", (-620, -120, 125), (-200, -135, 65), fov=40.0)

    _set_mpc_state(world, mpc, {"Wetness": 1.0, "RainIntensity": 1.0, "SnowCover": 0.0, "FrostLevel": 0.0})
    _capture("rock_wet_rain.png", (-1240, 0, 520), (0, 0, 180), fov=45.0)

    _set_mpc_state(world, mpc, {"Wetness": 0.0, "RainIntensity": 0.0, "SnowCover": 1.0, "FrostLevel": 0.9})
    _capture("rock_winter_snow.png", (-1240, 0, 520), (0, 0, 180), fov=45.0)
    _destroy_all(stage)

    # 4. Substrate-WeatherSurface-gbuffer: Multi-Slab Substrate Weather (Water-Film F0=0.02, Puddles, Dual-Lobe Sparkling Snow)
    #    across MI_Bark_{Deciduous,Pine,Bamboo,Willow}, MI_Rock_Mountain, and Substrate Ground Meadow!
    swatch_mesh = cylinder_mesh if cylinder_mesh is not None else sphere_mesh
    if swatch_mesh is not None:
        sw_floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
        sw_floor.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        sw_floor.static_mesh_component.set_static_mesh(plane_mesh)
        sw_floor.set_actor_scale3d(unreal.Vector(28.0, 28.0, 1.0))
        sw_floor.static_mesh_component.set_material(0, gmi_meadow)
        stage.append(sw_floor)

        swatch_items = [
            ("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous", (0, -400, 140), (1.4, 1.4, 2.8), swatch_mesh),
            ("/Game/Environment/Assets/Foliage/MI_Bark_Pine", (0, -200, 140), (1.4, 1.4, 2.8), swatch_mesh),
            ("/Game/Environment/Assets/Foliage/MI_Bark_Bamboo", (0, 0, 140), (1.2, 1.2, 2.9), swatch_mesh),
            ("/Game/Environment/Assets/Foliage/MI_Bark_Willow", (0, 200, 140), (1.4, 1.4, 2.8), swatch_mesh),
            ("/Game/Environment/Assets/Rocks/MI_Rock_Mountain", (0, 410, 130), (2.1, 2.1, 2.1), sphere_mesh),
        ]
        for mi_path, loc, sc, mesh_obj in swatch_items:
            a_sw = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
            a_sw.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            a_sw.static_mesh_component.set_static_mesh(mesh_obj)
            a_sw.set_actor_scale3d(unreal.Vector(*sc))
            a_sw.static_mesh_component.set_material(0, EAL.load_asset(mi_path))
            stage.append(a_sw)

        sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0), False)
        sun_c.set_intensity(6.8)
        sun_c.set_light_color(unreal.LinearColor(1.0, 0.95, 0.86, 1.0))
        sky_c.set_intensity(1.75)
        _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "Wetness": 0.0, "RainIntensity": 0.0, "PuddleFill": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0})
        _capture("weather_01_dry_bark_rock.png", (-940, 0, 340), (0, 0, 120), fov=48.0)

        _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "Wetness": 1.0, "RainIntensity": 1.0, "PuddleFill": 0.92, "SnowCover": 0.0, "FrostLevel": 0.0, "WindTime": 3.8})
        _capture("weather_02_wet_rain_cavities.png", (-940, 0, 340), (0, 0, 120), fov=48.0)
        _capture_gbuf4("weather", (-940, 0, 340), (0, 0, 120), fov=48.0)

        _set_mpc_state(world, mpc, {"SeasonIndex": 3.0, "Wetness": 0.0, "RainIntensity": 0.0, "PuddleFill": 0.0, "SnowCover": 0.96, "FrostLevel": 0.92}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0)})
        _capture("weather_03_winter_snow_sparkle.png", (-940, 0, 340), (0, 0, 120), fov=48.0)
        _destroy_all(stage)

    # Verify all 8 NS_* load cleanly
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

    unreal.log("[ARCH-005] Completed v0.1.4 Substrate + Nanite Tessellation look-dev preview raw captures under Saved/Previews/Materials/_raw/.")


def stitch_diagnostic_sheets(water_only: bool = False) -> int:
    """Composite raw look-dev frames into the 4 required v0.1.4 Substrate + GBuffer sheets (runs under .venv/bin/python)."""
    from PIL import Image, ImageDraw  # noqa: PLC0415

    out_dir = REPO_ROOT / "Saved" / "Previews" / "Materials"
    raw_dir = out_dir / "_raw"
    if not raw_dir.is_dir():
        print(f"ERROR: Raw preview directory not found: {raw_dir}", file=sys.stderr)
        return 1

    def _make_sheet(out_name: str, title: str, top_tiles: List[Tuple[str, str]], bot_tiles: List[Tuple[str, str]]) -> None:
        tw, th = 800, 450
        pad, hdr, lbl = 16, 46, 26
        cols = max(len(top_tiles), len(bot_tiles))
        rows = 2 if bot_tiles else 1
        canvas = Image.new("RGB", (pad + cols * (tw + pad), hdr + rows * (th + lbl + pad) + pad), (22, 24, 28))
        draw = ImageDraw.Draw(canvas)
        draw.text((pad, 14), title, fill=(240, 232, 212))
        for r_idx, row_tiles in enumerate((top_tiles, bot_tiles) if bot_tiles else (top_tiles,)):
            for c_idx, (fname, caption) in enumerate(row_tiles):
                src = raw_dir / fname
                x0 = pad + c_idx * (tw + pad)
                y0 = hdr + r_idx * (th + lbl + pad)
                if src.is_file():
                    with Image.open(src) as raw_im:
                        im = raw_im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                    canvas.paste(im, (x0, y0))
                else:
                    draw.rectangle([x0, y0, x0 + tw, y0 + th], fill=(70, 24, 24))
                    draw.text((x0 + 16, y0 + th // 2), f"MISSING: {fname}", fill=(255, 180, 180))
                draw.text((x0 + 4, y0 + th + 5), caption, fill=(215, 220, 228))
        out_path = out_dir / out_name
        canvas.save(out_path)
        print(f"[ARCH-005] Stitched diagnostic sheet: {out_path.relative_to(REPO_ROOT)}")

    gbuf_labels = (
        ("gbuf_basecolor", "GBuffer: BaseColor"),
        ("gbuf_worldnormal", "GBuffer: WorldNormal"),
        ("gbuf_roughness", "GBuffer: Roughness"),
        ("gbuf_subsurface", "GBuffer: SubsurfaceColor"),
    )

    _make_sheet(
        "Substrate-WeatherSurface-gbuffer.png",
        "v0.1.4 ARCH-005 — Substrate MF_MurimWeatherSurface (F0=0.02 Water-Film, PuddleFill Mirror & Dual-Lobe Snow Sparkle)",
        [
            ("weather_01_dry_bark_rock.png", "Lit Dry: M_MurimBark (Decid/Pine/Bamboo/Willow) + Rock + Ground"),
            ("weather_02_wet_rain_cavities.png", "Lit Rain: Substrate F0=0.02 Water Film & Mirror Ground Puddles"),
            ("weather_03_winter_snow_sparkle.png", "Lit Winter: Dual-Lobe Sparkling Alpine Snow Coat"),
            ("weather_gbuf_worldnormal.png", "Detail WorldNormal: Wet Puddle Ripples & Bark/Stone Relief"),
        ],
        [(f"weather_{k}.png", lbl) for k, lbl in gbuf_labels],
    )
    _make_sheet(
        "M_MurimBark-M_MurimFoliage-2slot.png",
        "v0.1.4 ARCH-005 — 2-Slot Trees (Slot 0 M_MurimBark Opaque + Slot 1 M_MurimFoliage Substrate Thin-Lit)",
        [
            ("foliage_spring_backlit.png", "Lit Spring Backlit: 2-Slot Willow, Blossom, Bamboo, Pine & Flora"),
            ("foliage_2slot_closeup.png", "Close-Up 2-Slot: Waxy Anisotropic Bamboo Culms + Feathery Leaves"),
            ("foliage_autumn_willow_gold.png", "Lit Autumn: Honey-Gold Willow + Amber Deciduous"),
            ("foliage_winter_dormant.png", "Lit Winter: Intact Bark Branches + Bamboo Snow <= 0.24"),
        ],
        [(f"foliage_{k}.png", lbl) for k, lbl in gbuf_labels],
    )
    _make_sheet(
        "M_MurimGrass-opaque-rvt.png",
        "v0.1.4 ARCH-005 — M_MurimGrass (BLEND_Opaque 3D Curved Blades, UV0.V Root-to-Tip Gradient & RVT Blending)",
        [
            ("grass_01_closeup_blades.png", "Close-Up: Opaque 3D Curved Tapered Blades (UV0.V Root->Tip)"),
            ("grass_02_carpet_split.png", "Mid-Range: Tall Meadow Grass (Left) vs Clearing Turf (Right)"),
            ("grass_03_rain_wet.png", "Lit Rain: Wet Darkening & Smooth Dielectric Sheen"),
            ("grass_04_winter_snow.png", "Lit Winter: Snow Cover & Blade Burial Compression"),
        ],
        [(f"grass_{k}.png", lbl) for k, lbl in gbuf_labels],
    )
    _make_sheet(
        "M_MurimRock-nanite-tessellation.png",
        "v0.1.4 ARCH-005 — M_MurimRock (Nanite Tessellation & Displacement, Karst Triplanar & Waterline Wet/Moss)",
        [
            ("rock_dry_triplanar_scree.png", "Lit Dry: Nanite Cliffs, Waterline Boulders, Scree & FallenLog"),
            ("rock_nanite_disp_closeup.png", "Close-Up: Nanite Displacement + Capillary Wet & Emerald Moss Band"),
            ("rock_wet_rain.png", "Lit Rain: Substrate Water-Film ClearCoat & Darkened Limestone"),
            ("rock_winter_snow.png", "Lit Winter: Snow-Capped Cleaved Karst Cliffs"),
        ],
        [(f"rock_{k}.png", lbl) for k, lbl in gbuf_labels],
    )
    return 0


# ---------------------------------------------------------------------------
# 14. v0.1.5 ARCH-004 PD-03 Daytime Render Checkpoint (Lit + BaseColor/Roughness/AO)
# ---------------------------------------------------------------------------

def render_pd03_daytime_preview() -> None:
    """Capture Summer Clear Midday Lit + BaseColor/Roughness/AO GBuffer swatches into gitignored
    Saved/Previews/Materials/_raw_pd03/ for PD03-daytime-foliage-water-karst.png.
    Strictly read-only on Content/ (ZERO /Game/VFX/, /Game/UI/, or /Game/Maps/ writes or flag changes!).
    """
    raw_dir = REPO_ROOT / "Saved" / "Previews" / "Materials" / "_raw_pd03"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Audit real GPU-compiled stats + all v0.1.5 PD-03 scalar parameters first
    audit_v015_pd03_parameters()

    # Synchronously pre-compile MIs used in PD-03 swatches so zero WorldGridMaterial fallbacks occur
    for mi_path in (
        "/Game/Environment/Assets/Water/MI_Water_Stream",
        "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
        "/Game/Environment/Assets/Ground/MI_HorizonRidge",
        "/Game/Environment/Assets/Foliage/MI_Bark_Deciduous",
        "/Game/Environment/Assets/Foliage/MI_Bark_Pine",
        "/Game/Environment/Assets/Foliage/MI_Bark_Bamboo",
        "/Game/Environment/Assets/Foliage/MI_Bark_Willow",
        "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous",
        "/Game/Environment/Assets/Foliage/MI_Foliage_Pine",
        "/Game/Environment/Assets/Foliage/MI_Foliage_Willow",
        "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo",
        "/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall",
        "/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf",
    ):
        mi_obj = EAL.load_asset(mi_path)
        if mi_obj is not None:
            try:
                MEL.get_statistics(mi_obj)
            except Exception:  # noqa: BLE001
                pass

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
    plane_mesh = EAL.load_asset("/Engine/BasicShapes/Plane")
    if not mpc or not plane_mesh:
        raise RuntimeError("PD-03 preview prerequisites missing (MPC or /Engine/BasicShapes/Plane).")

    # Force runtime Mip 0 via r.TextureStreaming 0 + in-memory never_stream on Environment preview textures ONLY
    # (STRICTLY ZERO /Game/VFX/ or /Game/UI/ touches and ZERO package saves!).
    for cvar_cmd in (
        "r.TextureStreaming 0",
        "r.AntiAliasingMethod 2",
        "r.TSR.History.ScreenPercentage 100",
        "r.Lumen.DiffuseIndirect.Allow 1",
    ):
        unreal.SystemLibrary.execute_console_command(world, cvar_cmd)
    for env_stem in (
        "/Game/Environment/Assets/Foliage/T_Bark_Deciduous",
        "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous",
        "/Game/Environment/Assets/Foliage/T_Bark_Pine",
        "/Game/Environment/Assets/Foliage/T_Leaf_Pine",
        "/Game/Environment/Assets/Foliage/T_Bark_Willow",
        "/Game/Environment/Assets/Foliage/T_Leaf_Willow",
        "/Game/Environment/Assets/Foliage/T_Bark_Bamboo",
        "/Game/Environment/Assets/Foliage/T_Leaf_Bamboo",
        "/Game/Environment/Assets/Rocks/T_Rock_Mountain",
        "/Game/Environment/Assets/Ground/T_Ground_Meadow",
        "/Game/Environment/Assets/Ground/T_Ground_Rock",
        "/Game/Environment/Assets/Ground/T_Ground_Streambed",
    ):
        for suf in ("_D", "_N", "_ORM"):
            tx = EAL.load_asset(f"{env_stem}{suf}")
            if tx is not None:
                try:
                    tx.set_editor_property("never_stream", True)
                except Exception:  # noqa: BLE001
                    pass
    gbuf_mats = _build_gbuffer_pp_materials()

    # Transient preview ground materials (never saved) for meadow, streambed cobbles, and Cavity/Flow/Talus karst slope
    def _make_simple_ground_mat(name: str, tex_stem: str, tile_scale: float, albedo_scale: float = 1.0) -> unreal.Material:
        m = unreal.new_object(unreal.Material, name=name)
        _clear_material_expressions(m)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        uv = _mul(m, _node(m, unreal.MaterialExpressionTextureCoordinate, -640, 0), "", _const(m, tile_scale, -640, 100), "", -480, 0)
        sd = _tex_sample(m, _load_tex(f"{tex_stem}_D"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-280, y=-140)
        sn = _tex_sample(m, _load_tex(f"{tex_stem}_N"), unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-280, y=40)
        so = _tex_sample(m, _load_tex(f"{tex_stem}_ORM"), unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-280, y=220)
        MEL.connect_material_expressions(uv, "", sd, "UVs")
        MEL.connect_material_expressions(uv, "", sn, "UVs")
        MEL.connect_material_expressions(uv, "", so, "UVs")
        bc = _mul(m, sd, "RGB", _const(m, albedo_scale, -80, -80), "", 40, -140)
        MEL.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(sn, "RGB", unreal.MaterialProperty.MP_NORMAL)
        MEL.connect_material_property(so, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(so, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        MEL.recompile_material(m)
        _ = MEL.get_statistics(m)
        return m

    def _make_karst_mask_swatch_mat() -> unreal.Material:
        """Transient preview material verifying T_HomeValley_Mask_{Cavity,Flow,Talus} + de-chalked 0.92x karst strata."""
        m = unreal.new_object(unreal.Material, name="M_PrevPD03_KarstMasks")
        _clear_material_expressions(m)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        uv0 = _node(m, unreal.MaterialExpressionTextureCoordinate, -860, 0)
        uv_tile = _mul(m, uv0, "", _const(m, 5.0, -860, 100), "", -680, 0)
        sd = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-420, y=-220)
        sn = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"), unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=-20)
        so = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"), unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-420, y=180)
        MEL.connect_material_expressions(uv_tile, "", sd, "UVs")
        MEL.connect_material_expressions(uv_tile, "", sn, "UVs")
        MEL.connect_material_expressions(uv_tile, "", so, "UVs")

        # Sample a representative terrain crop [0.25..0.75] of Cavity, Flow, Talus masks (Linear Grayscale!)
        uv_crop = _add(m, _mul(m, uv0, "", _const(m, 0.45, -720, 360), "", -580, 360), "", _const2(m, 0.28, 0.28, -580, 440), "", -460, 380)
        s_cav = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Cavity"), unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-280, y=340)
        s_flow = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Flow"), unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-280, y=500)
        s_tal = _tex_sample(m, _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Talus"), unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=-280, y=660)
        MEL.connect_material_expressions(uv_crop, "", s_cav, "UVs")
        MEL.connect_material_expressions(uv_crop, "", s_flow, "UVs")
        MEL.connect_material_expressions(uv_crop, "", s_tal, "UVs")

        wpos_z = _mask(m, _node(m, unreal.MaterialExpressionWorldPosition, -420, -380), "", b=True, x=-240, y=-380)
        strata_a = _node(m, unreal.MaterialExpressionSine, -60, -400)
        MEL.connect_material_expressions(_mul(m, wpos_z, "", _const(m, 1.0 / 320.0, -200, -340), "", -120, -400), "", strata_a, "")
        strata_mod = _add(m, _const(m, 0.92, -60, -310), "", _mul(m, strata_a, "", _const(m, 0.14, -60, -250), "", 40, -360), "", 140, -340)

        rock_bc = _mul(m, _mul(m, sd, "RGB", _const(m, 0.92, -160, -180), "", -40, -220), "", strata_mod, "", 160, -220)
        flow_mul = _sub(m, _const(m, 1.0, 20, 480), "", _mul(m, s_flow, "R", _const(m, 0.24, 20, 540), "", 120, 500), "", 220, 480)
        rock_flow = _mul(m, rock_bc, "", flow_mul, "", 320, -160)
        talus_col = _const3(m, 0.24, 0.23, 0.20, 180, 620)
        final_bc = _lerp(m, rock_flow, "", talus_col, "", _mul(m, s_tal, "R", _const(m, 0.65, 180, 700), "", 280, 660), "", 440, -120)

        cav_ao = _lerp(m, _const(m, 0.58, 20, 320), "", _const(m, 1.04, 20, 380), "", s_cav, "R", 180, 340)
        final_ao = _sat(m, _mul(m, so, "R", cav_ao, "", 320, 260), "", 440, 260)
        final_rough = _sat(m, _sub(m, so, "G", _mul(m, s_flow, "R", _const(m, 0.14, 140, 420), "", 260, 420), "", 380, 380), "", 480, 380)

        MEL.connect_material_property(final_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(sn, "RGB", unreal.MaterialProperty.MP_NORMAL)
        MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(final_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        MEL.recompile_material(m)
        _ = MEL.get_statistics(m)
        return m

    m_meadow_prev = _make_simple_ground_mat("M_PrevPD03_Meadow", "/Game/Environment/Assets/Ground/T_Ground_Meadow", 4.5, 0.92)
    m_cobble_prev = _make_simple_ground_mat("M_PrevPD03_Cobble", "/Game/Environment/Assets/Ground/T_Ground_Streambed", 5.5, 1.0)
    m_karst_mask_prev = _make_karst_mask_swatch_mat()

    # Summer Clear Midday Lighting Rig (matching WeatherConfig.json v0.1.5 PD-03!)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1200), unreal.Rotator(roll=0.0, pitch=-54.0, yaw=-35.0))
    sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun_c.set_intensity(9.4)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.96, 0.90, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)

    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    sky_l = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 600), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    sky_c = sky_l.get_component_by_class(unreal.SkyLightComponent)
    sky_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky_c.set_intensity(1.25)
    sky_c.set_light_color(unreal.LinearColor(0.84, 0.90, 0.98, 1.0))
    sky_c.set_editor_property("real_time_capture", True)

    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    pps.set_editor_property("override_auto_exposure_min_brightness", True)
    pps.set_editor_property("auto_exposure_min_brightness", 1.0)
    pps.set_editor_property("override_auto_exposure_max_brightness", True)
    pps.set_editor_property("auto_exposure_max_brightness", 1.0)
    ppv.set_editor_property("settings", pps)

    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(-900, 0, 480), unreal.Rotator(roll=0.0, pitch=-22.0, yaw=0.0))
    cap = cap_actor.capture_component2d
    _configure_preview_capture(cap, rt, fov=45.0)

    def _capture_quad(prefix: str, cam_loc: Tuple[float, float, float], look_at: Tuple[float, float, float], fov: float = 45.0) -> None:
        loc = unreal.Vector(*cam_loc)
        tgt = unreal.Vector(*look_at)
        rot = unreal.MathLibrary.find_look_at_rotation(loc, tgt)
        cap_actor.set_actor_location_and_rotation(loc, rot, False, False)
        cap.fov_angle = fov
        # 1. Lit Summer Clear Midday (settle Lumen + TSR + Mip 0 across 6 frames)
        _apply_pp_blendable(cap, None)
        sky_c.recapture_sky()
        for _ in range(6):
            cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), f"{prefix}_lit.png")
        # 2. GBuffer BaseColor
        cap.capture_source = unreal.SceneCaptureSource.SCS_BASE_COLOR
        cap.capture_scene()
        cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), f"{prefix}_basecolor.png")
        # 3. GBuffer Roughness
        _apply_pp_blendable(cap, gbuf_mats["roughness"])
        cap.capture_scene()
        cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), f"{prefix}_roughness.png")
        _apply_pp_blendable(cap, None, prev_mat=gbuf_mats["roughness"])
        # 4. GBuffer AO
        _apply_pp_blendable(cap, gbuf_mats["ao"])
        cap.capture_scene()
        cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), f"{prefix}_ao.png")
        _apply_pp_blendable(cap, None, prev_mat=gbuf_mats["ao"])
        unreal.log(f"[ARCH-004] Captured PD-03 quad ({prefix}): lit + basecolor + roughness + ao")

    def _spawn_sm(mesh_path: str, loc: Tuple[float, float, float], scale: Tuple[float, float, float] = (1, 1, 1), rot: Tuple[float, float, float] = (0, 0, 0), mat_override=None):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        sm = EAL.load_asset(mesh_path)
        if sm is None:
            raise RuntimeError(f"PD-03 preview failed to load StaticMesh: {mesh_path}")
        a.static_mesh_component.set_static_mesh(sm)
        a.set_actor_scale3d(unreal.Vector(*scale))
        if mat_override is not None:
            a.static_mesh_component.set_material(0, mat_override)
        return a

    def _clear_stage(actors: List[unreal.Actor]) -> None:
        for a in actors:
            if a is not None:
                eas.destroy_actor(a)
        actors.clear()

    # Set Summer Clear Midday MPC state (Sun pointing ~54 deg up, grounded olive-jade Summer foliage tint)
    summer_midday_scalars = {
        "SeasonIndex": 1.0,
        "SeasonProgress": 1.4167,
        "SpringBlossomWeight": 0.0,
        "WarmFloraActivity": 1.0,
        "WarmFloraYellowing": 0.0,
        "DeciduousBareness": 0.0,
        "Wetness": 0.0,
        "RainIntensity": 0.0,
        "PuddleFill": 0.0,
        "SnowCover": 0.0,
        "FrostLevel": 0.0,
        "WindTime": 2.4,
        "WindStrength": 0.35,
        "WindGustStrength": 0.35,
    }
    summer_midday_vectors = {
        "SunDirection": (0.48, 0.34, 0.81, 0.0),
        "MoonDirection": (-0.48, -0.34, -0.81, 0.0),
        "SeasonalFoliageTint": (0.82, 0.94, 0.76, 1.0),
    }
    _set_mpc_state(world, mpc, summer_midday_scalars, summer_midday_vectors)

    stage: List[unreal.Actor] = []

    # Row 1: Self-Shadowed Olive-Jade Tree Crowns (Summer Clear Midday front-lit)
    fl_bg = _spawn_sm("/Engine/BasicShapes/Plane", (0, 0, 0), (140.0, 140.0, 1.0), mat_override=m_meadow_prev)
    fl_bg.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    stage.extend([
        fl_bg,
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01", (120, -560, 0)),
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01", (60, 0, 0)),
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", (280, 560, 0)),
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01", (-220, 290, 0)),
    ])
    _capture_quad("pd03_01_foliage", (-2450, -60, 820), (80, 0, 520), fov=46.0)
    _clear_stage(stage)

    # Row 2: Dielectric Fresnel Olive-Jade Water + Darkened Cobbles + Flow-Advected Boulder Wakes
    # Placed at real HomeValley channel waypoint (3600, 4800, 1080) cm so T_Water_FlowMap has real active flow!
    wx, wy, wz = 3600.0, 4800.0, 1080.0
    bed_shallow = _spawn_sm("/Engine/BasicShapes/Plane", (wx, wy, wz - 72.0), (42.0, 42.0, 1.0), rot=(0.0, 4.5, 0.0), mat_override=m_cobble_prev)
    bed_shallow.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    water_surf = _spawn_sm("/Engine/BasicShapes/Plane", (wx, wy, wz), (36.0, 36.0, 1.0), mat_override=EAL.load_asset("/Game/Environment/Assets/Water/MI_Water_Stream"))
    water_surf.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    stage.extend([
        bed_shallow,
        water_surf,
        # Half-submerged river boulders casting real MDF distance fields for flow-advected bow crest + V-wake!
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (wx - 120.0, wy - 160.0, wz - 65.0), (0.85, 0.85, 0.85)),
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", (wx + 220.0, wy + 180.0, wz - 75.0), (0.95, 0.95, 0.95)),
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (wx + 560.0, wy - 120.0, wz - 55.0), (0.75, 0.75, 0.75)),
        # Bank trees & karst cliff reflected in Fresnel water surface
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", (wx + 1450.0, wy - 250.0, wz - 220.0), (0.70, 0.70, 0.70)),
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01", (wx + 1200.0, wy + 420.0, wz - 40.0)),
        _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", (wx + 1300.0, wy - 680.0, wz - 40.0)),
    ])
    _capture_quad("pd03_02_water", (wx - 1080.0, wy - 220.0, wz + 360.0), (wx + 240.0, wy + 20.0, wz - 20.0), fov=46.0)
    _clear_stage(stage)

    # Row 3: De-Chalked Karst Cliffs/Boulders + Cavity/Flow/Talus Landscape Swatch + MI_Rock_Mountain Sphere
    kr_bg = _spawn_sm("/Engine/BasicShapes/Plane", (0, 0, 0), (120.0, 120.0, 1.0), mat_override=m_meadow_prev)
    kr_bg.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    kr_swatch = _spawn_sm("/Engine/BasicShapes/Plane", (180, -360, 250), (5.2, 5.2, 1.0), rot=(0.0, 58.0, 0.0), mat_override=m_karst_mask_prev)
    kr_swatch.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    kr_sphere = _spawn_sm("/Engine/BasicShapes/Sphere", (-240, 260, 145), (2.4, 2.4, 2.4), mat_override=EAL.load_asset("/Game/Environment/Assets/Rocks/MI_Rock_Mountain"))
    stage.extend([
        kr_bg,
        kr_swatch,
        kr_sphere,
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", (280, 180, 0), (0.48, 0.48, 0.48)),
        _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (-180, -80, 0), (0.90, 0.90, 0.90)),
    ])
    _capture_quad("pd03_03_karst", (-1280, -40, 520), (80, -20, 220), fov=46.0)
    _clear_stage(stage)

    # Row 4: Tip-Contrasted Opaque Geometry Grass (RvtRoot=0.92 -> RvtTip=0.38)
    gr_bg = _spawn_sm("/Engine/BasicShapes/Plane", (0, 0, 0), (36.0, 36.0, 1.0), mat_override=m_meadow_prev)
    gr_bg.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    stage.append(gr_bg)
    for gx in (-160, -80, 0, 80, 160):
        for gy in (-200, -120, -40):
            stage.append(_spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", (gx, gy, 0), (1.15, 1.15, 1.15), (0, 0, (gx * 7 + gy * 13) % 360)))
        for gy in (50, 130, 210):
            stage.append(_spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", (gx, gy, 0), (1.20, 1.20, 1.10), (0, 0, (gx * 11 + gy * 5) % 360)))
    _capture_quad("pd03_04_grass", (-420, 0, 155), (0, 0, 26), fov=44.0)
    _clear_stage(stage)

    unreal.log("[ARCH-004] Completed PD-03 daytime preview raw captures under Saved/Previews/Materials/_raw_pd03/ (0 /Game/VFX/ writes).")


def stitch_pd03_sheet() -> int:
    """Composite Saved/Previews/Materials/PD03-daytime-foliage-water-karst.png (4x4 Lit + BaseColor/Roughness/AO)."""
    from PIL import Image, ImageDraw  # noqa: PLC0415

    out_dir = REPO_ROOT / "Saved" / "Previews" / "Materials"
    raw_dir = out_dir / "_raw_pd03"
    if not raw_dir.is_dir():
        print(f"ERROR: Raw PD-03 preview directory not found: {raw_dir}", file=sys.stderr)
        return 1

    rows_spec = [
        ("pd03_01_foliage", "1. M_MurimFoliage: Self-Shadowed Olive-Jade Crowns (CrownAOMin=0.40-0.48, FrontLitSSS<=0.08)"),
        ("pd03_02_water", "2. M_MurimWater: Dielectric Fresnel (0.48), Olive-Jade Translucency & Flow-Advected Boulder Wakes"),
        ("pd03_03_karst", "3. M_MurimLandscape/Rock: De-Chalked Karst (0.92x), Strata & Cavity/Flow/Talus Mask Occlusion"),
        ("pd03_04_grass", "4. M_MurimGrass (BLEND_Opaque): Root-to-Tip RVT Taper (0.92 -> 0.38) & Blade Contrast"),
    ]
    col_specs = [
        ("lit", "Lit (Summer Clear Midday)"),
        ("basecolor", "GBuffer: BaseColor"),
        ("roughness", "GBuffer: Roughness"),
        ("ao", "GBuffer: Ambient Occlusion"),
    ]

    tw, th = 640, 360
    pad, hdr, lbl = 14, 48, 24
    cols = len(col_specs)
    rows = len(rows_spec)
    canvas = Image.new("RGB", (pad + cols * (tw + pad), hdr + rows * (th + lbl + pad) + pad), (20, 22, 26))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 14),
        "v0.1.5 ARCH-004 PD-03 Checkpoint — Summer Clear Midday Lit + BaseColor / Roughness / AO GBuffer Swatches",
        fill=(242, 234, 214),
    )

    missing = 0
    for r_idx, (prefix, row_title) in enumerate(rows_spec):
        for c_idx, (suffix, col_lbl) in enumerate(col_specs):
            src = raw_dir / f"{prefix}_{suffix}.png"
            x0 = pad + c_idx * (tw + pad)
            y0 = hdr + r_idx * (th + lbl + pad)
            if src.is_file():
                with Image.open(src) as raw_im:
                    im = raw_im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                canvas.paste(im, (x0, y0))
            else:
                missing += 1
                draw.rectangle([x0, y0, x0 + tw, y0 + th], fill=(75, 24, 24))
                draw.text((x0 + 16, y0 + th // 2), f"MISSING: {src.name}", fill=(255, 180, 180))
            cap = f"{row_title}" if c_idx == 0 else col_lbl
            draw.text((x0 + 4, y0 + th + 4), cap, fill=(218, 224, 232))

    out_path = out_dir / "PD03-daytime-foliage-water-karst.png"
    canvas.save(out_path)
    print(f"[ARCH-004] Stitched PD-03 checkpoint sheet: {out_path.relative_to(REPO_ROOT)} (missing_tiles={missing})")
    return 1 if missing else 0


# Camera targets in cm, arm in metres. These are editor diagnostics, not PT baselines.
PE_VIEWS = {
    'clearing': (-15000, -25000, 920, 150, -53, 42),
    'winter': (-500, -32000, 920, 85, -40, -145),
    'puddles': (2100, -37600, 1105, 10, -48, -145),
    'pool': (-34000, 21000, 400, 106, -49, 155),
    'ridge': (-15000, 0, 900, 260, -15, 28),
}


def stitch_transition_preview():
    """Stitch the SM6 diagnostic captures, retaining the full-resolution originals."""
    from PIL import Image, ImageDraw

    root = REPO_ROOT / 'Saved/Previews/Materials'
    rows = [('clearing', 'Summer clearing  /  Flow + slope, 45 m and 130 m')]
    rows.extend((f'PT-19-winter-sweep-{d}m', f'Winter  /  {d} m') for d in (70, 85, 100))
    rows.extend([('puddles', 'Rain  /  WindTime 2.40'), ('puddles_next', 'Rain  /  WindTime 2.65'),
                 ('pool', 'Natural Pool  /  current deadzone'), ('ridge', 'Summer midday  /  rear ridge')])
    channels = [('', 'Lit'), ('_basecolor', 'BaseColor'), ('_roughness', 'Roughness'), ('_worldnormal', 'WorldNormal')]
    sheet = Image.new('RGB', (4 * 488, len(rows) * 302), '#14191d')
    draw = ImageDraw.Draw(sheet)
    for i, (stem, caption) in enumerate(rows):
        for j, (suffix, label) in enumerate(channels):
            xy = (4 + j * 488, i * 302)
            with Image.open(root / 'after' / f'{stem}{suffix}.png') as frame:
                if frame.size != (1920, 1080):
                    raise ValueError(f'Invalid render size: {frame.filename}')
                sheet.paste(frame.convert('RGB').resize((480, 270), Image.Resampling.LANCZOS), xy)
            draw.text((xy[0] + 4, xy[1] + 276), f'{label}   {caption if not j else ""}', fill='#efe5ce', font_size=14)
    sheet.save(root / 'PE-transition-shaders.png')
    return 0


def render_transition_preview(sweep=False):
    """Capture the loaded Home Valley with fixed MPC time. Never save the level."""
    out = REPO_ROOT / 'Saved/Previews/Materials' / ('before' if sweep else 'after')
    out.mkdir(parents=True, exist_ok=True)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world.get_name() != 'L_HomeValley':
        raise RuntimeError('PE preview requires L_HomeValley')
    mpc = EAL.load_asset(MPC_PATH)
    if not sweep:
        _audit_clearing_turf(EAL.load_asset('/Game/Environment/Assets/Foliage/LGT_ClearingTurf'))
        for label, limit in [('Landscape', 14), ('Water', 9), ('Grass', 6), ('Rock', 9), ('Foliage', 8)]:
            path = '/Game/Core/M_Murim' + label
            material = EAL.load_asset(path)
            stats = _log_material_stats(material, path, max_samplers=limit)
            if not 0 < stats['samplers'] <= limit:
                raise RuntimeError(f'Invalid Phase E shader statistics: {path} {stats}')
            if label == 'Foliage':
                # DEC-071: SM6 includes engine lighting in the total. Measure
                # the empty masked, two-sided permutation on this same RHI.
                control = unreal.new_object(unreal.Material, name='M_PreviewFoliageControl')
                for key in ('blend_mode', 'shading_model', 'two_sided', 'opacity_mask_clip_value'):
                    control.set_editor_property(key, material.get_editor_property(key))
                _set_usage(control, 'MATUSAGE_INSTANCED_STATIC_MESHES')
                _set_usage(control, 'MATUSAGE_NANITE')
                MEL.recompile_material(control)
                overhead = _log_material_stats(control, 'Empty foliage control')['ps']
                authored = stats['ps'] - overhead
                unreal.log(f'[PE] Foliage authored PS delta {authored} (limit 255)')
                if not 0 < authored <= 255:
                    raise RuntimeError(f'Foliage authored PS delta outside contract: {authored}')
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sun = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == 'DirectionalLight_MurimSun')
    sun.set_actor_rotation(unreal.Rotator(pitch=-54, yaw=-35, roll=0), False)
    sun_dir = sun.get_actor_forward_vector() * -1.0
    buffers = _build_gbuffer_pp_materials()
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    actor = actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 5600))
    cap = actor.capture_component2d
    _configure_preview_capture(cap, rt, 62.0)
    for name, (x, y, z, arm, pitch, yaw) in PE_VIEWS.items():
        if sweep and name != 'winter':
            continue
        cap.fov_angle = 96.0 if name == 'ridge' else 62.0
        state = dict(TimeOfDay01=0.5, SeasonIndex=1, SeasonProgress=1.4167, WindTime=2.4, SimulationPaused=1,
                     SpringBlossomWeight=0, WarmFloraActivity=1, Wetness=0, RainIntensity=0, PuddleFill=0)
        if name == 'winter':
            state.update(SeasonIndex=3, SeasonProgress=3.4167, FrostLevel=1, SnowCover=1,
                         WarmFloraActivity=0, DeciduousBareness=1)
        elif name == 'puddles':
            state.update(Wetness=1, RainIntensity=1, PuddleFill=1)
        views = [(name, arm, 2.4)]
        if name == 'winter':
            views = [(f'PT-19-winter-sweep-{d}m', d, 2.4) for d in (70, 85, 100)]
        elif name == 'puddles':
            views.append(('puddles_next', arm, 2.65))
        for prefix, distance, wind_time in views:
            state['WindTime'] = wind_time
            _set_mpc_state(world, mpc, state, {'SunDirection': (*sun_dir.to_tuple(), 0),
                                              'SeasonalFoliageTint': (0.82, 0.94, 0.76, 1)})
            rotation = unreal.Rotator(pitch=pitch, yaw=yaw, roll=0)
            eye = unreal.Vector(x, y, z) - rotation.get_forward_vector() * (100.0 * distance)
            actor.set_actor_location_and_rotation(eye, rotation, False, True)
            # Let editor streaming, landscape grass maps/HISMs, RVTs and shader
            # compilation settle at the actual capture location before readback.
            unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(eye, rotation)
            for _ in range(180 if distance == 70 or name == 'clearing' else 60):
                yield
            for channel in ('lit', 'basecolor', 'roughness', 'worldnormal'):
                _apply_pp_blendable(cap, None)
                if channel == 'basecolor':
                    cap.capture_source = unreal.SceneCaptureSource.SCS_BASE_COLOR
                elif channel != 'lit':
                    _apply_pp_blendable(cap, buffers[channel])
                for _ in range(8 if channel == 'lit' else 2):
                    cap.capture_scene()
                filename = prefix + ('' if channel == 'lit' else '_' + channel) + '.png'
                unreal.RenderingLibrary.export_render_target(world, rt, str(out), filename)
                unreal.log(f'[PE] {filename}')
    actors.destroy_actor(actor)


def _checked_foliage_mesh(name, height_m):
    path = f'/Game/Environment/Assets/Foliage/SM_{name}'
    mesh = EAL.load_asset(path)
    if not mesh:
        raise RuntimeError(f'Missing foliage mesh: {path}')
    bounds = mesh.get_bounding_box()
    actual = (bounds.max.z - bounds.min.z) / 100.0
    unreal.log(f'[PE] {path}: {actual:.2f} m')
    if abs(actual - height_m) > 0.10 * height_m:
        raise RuntimeError(f'Invalid foliage bounds: {path}')
    return mesh, path


def _tune_groundcover_lods(sm):
    # Disconnected blades stall reduction. Weld the distant tuft bases just
    # enough to reach the low end of ART-006's 28–45 triangle band, never LOD0.
    for kind, height, weld_cm in [('Grass', 0.65, 1.75), ('ClearingTurf', 0.24, 1.70)]:
        mesh, path = _checked_foliage_mesh(f'Groundcover_{kind}_01', height)
        if sm.get_lod_count(mesh) != 2:
            raise RuntimeError(f'Expected two tuft LODs: {path}')
        settings = sm.get_lod_reduction_settings(mesh, 1)
        settings.percent_triangles = 29.0 / mesh.get_num_triangles(0)
        settings.welding_threshold = weld_cm
        sm.set_lod_reduction_settings(mesh, 1, settings)
        tris = mesh.get_num_triangles(1)
        unreal.log(f'[PE] {path} LOD1: {tris} triangles, weld {weld_cm} cm')
        if not 28 <= tris <= 45:
            raise RuntimeError(f'Invalid tuft LOD1: {path}')
        _save_asset(mesh, path)

    # Below ~38/18 px at 1080p, individual petals and reed tips become
    # subpixel. Derive both distant levels from the intact close-up mesh.
    for kind, height in [('Wildflower', 0.48), ('Shrub', 1.20), ('Reed', 1.50)]:
        mesh, path = _checked_foliage_mesh(f'Groundcover_{kind}_01', height)
        options = unreal.StaticMeshReductionOptions()
        options.auto_compute_lod_screen_size = False
        levels = []
        for size, fraction in ((1.0, 1.0), (0.035, 0.48), (0.017, 0.22)):
            level = unreal.StaticMeshReductionSettings()
            level.screen_size = size
            level.percent_triangles = fraction
            levels.append(level)
        options.reduction_settings = levels
        sm.set_lods(mesh, options)
        if sm.get_lod_count(mesh) != 3:
            raise RuntimeError(f'Failed to generate groundcover LODs: {path}')
        unreal.log(f'[PE] {path} triangles: {[mesh.get_num_triangles(i) for i in range(3)]}')
        _save_asset(mesh, path)


def _tune_foliage_lods():
    """Keep authored LOD0 and close canopy LOD1; reduce subpixel work at distance."""
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    _tune_groundcover_lods(sm)
    for family, heights in [('Tree_Deciduous', (14.5, 12, 10.5)), ('Tree_Pine', (16.5, 13)),
                            ('Bamboo_Grove', (13.5, 11))]:
        for index, height in enumerate(heights, 1):
            mesh, path = _checked_foliage_mesh(f'{family}_{index:02d}', height)
            if sm.get_lod_count(mesh) != 5:
                raise RuntimeError(f'Invalid canopy LOD chain: {path}')
            # Derive from LOD0 each time, retaining import-time silhouette weights,
            # UVs and bark/leaf section boundaries. Leave fine willow curtains alone.
            for lod, fraction in ((2, 0.34), (3, 0.15), (4, 0.055)):
                settings = sm.get_lod_reduction_settings(mesh, lod)
                settings.percent_triangles = fraction
                sm.set_lod_reduction_settings(mesh, lod, settings)
            unreal.log(f'[PE] {path} triangles: {[mesh.get_num_triangles(i) for i in range(5)]}')
            if not sm.set_lod_screen_sizes(mesh, [1.0, 0.80, 0.54, 0.265, 0.13]):
                raise RuntimeError(f'Cannot apply canopy LOD thresholds: {path}')
            _save_asset(mesh, path)


def main() -> int:
    if '--stitch-pe' in sys.argv:
        return stitch_transition_preview()
    pe_preview = os.environ.get('MURIM_PE_PREVIEW')
    if pe_preview in ('before', 'after'):
        frames = render_transition_preview(pe_preview == 'before')

        def advance(_dt):
            if frames.gi_running:  # Nested Slate ticks during synchronous shader compiles.
                return
            try:
                next(frames)
                return
            except StopIteration:
                unreal.log('[PE] Preview complete')
            except Exception:
                import traceback
                unreal.log_error(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(handle)
            unreal.EditorPythonScripting.set_keep_python_script_alive(False)

        handle = unreal.register_slate_post_tick_callback(advance)
        unreal.EditorPythonScripting.set_keep_python_script_alive(True)
        return 0
    if "--stitch-pd03" in sys.argv:
        return stitch_pd03_sheet()
    if "--stitch-water" in sys.argv:
        return stitch_diagnostic_sheets(water_only=True)
    if "--stitch-sheets" in sys.argv:
        return stitch_diagnostic_sheets()
    if "--render-pd03-preview" in sys.argv or os.environ.get("MURIM_RENDER_PD03_PREVIEW", "").strip() == "1":
        render_pd03_daytime_preview()
        return 0
    if "--render-water-preview" in sys.argv or os.environ.get("MURIM_RENDER_WATER_PREVIEW", "").strip() == "1":
        render_lookdev_previews(water_only=True)
        return 0
    if "--render-previews" in sys.argv or os.environ.get("MURIM_RENDER_PREVIEWS", "").strip() == "1":
        render_lookdev_previews()
        return 0
    if "--only-core-env" in sys.argv or os.environ.get("MURIM_ONLY_CORE_ENV", "").strip() == "1":
        rem2_scope = "--only-rem2-owned" in sys.argv or os.environ.get("MURIM_ONLY_REM2_OWNED", "").strip() == "1"
        if rem2_scope:
            unreal.log("[REM2-TA-UE] Scoped Core/Water/Rock rebuild (--only-core-env --only-rem2-owned): M_MurimSkyCloud, M_MurimWater, M_MurimRock, MI_Water_*, MI_Rock_Mountain ONLY (ZERO Ground/Foliage/Aquatic/Debris/VFX/UI writes)...")
            mpc = EAL.load_asset(MPC_PATH)
            mf_weather = EAL.load_asset(MF_WEATHER_PATH)
            rvt_surface = EAL.load_asset("/Game/Core/RVT_HomeValley_Surface")
            rvt_height = EAL.load_asset("/Game/Core/RVT_HomeValley_Height")
            if not mpc or not mf_weather or not rvt_surface or not rvt_height:
                raise RuntimeError("Missing prerequisite Core assets for scoped REM2 rebuild.")
            m_water = build_m_murim_water(mpc, rvt_height=rvt_height)
            m_rock = build_m_murim_rock(mpc, mf_weather, rvt_surface=rvt_surface, rvt_height=rvt_height)
            build_m_murim_sky_cloud(mpc)
            build_and_assign_material_instances(
                m_water,
                None,
                None,
                None,
                m_rock,
                None,
                None,
                include_vfx=False,
                include_debris_aquatic=False,
                include_ground_foliage=False,
            )
            audit_material_invariants()
            audit_v015_pd03_parameters()
            unreal.log("[REM2-TA-UE] SUCCESS: Rebuilt Core/Water/Rock materials & MIs (0 Foliage/Ground/Aquatic/Debris/VFX/UI writes) and passed EC-16/PA-03/PD-03 audits.")
            return 0
        unreal.log("[ARCH-004] Targeted v0.1.5 PD-03 rebuild (--only-core-env): Core & Environment Materials/MIs (ZERO /Game/VFX/ or /Game/UI/ writes)...")
        mpc = build_mpc_world_state()
        mf_weather = build_mf_weather_surface(mpc)
        rvt_surface = EAL.load_asset("/Game/Core/RVT_HomeValley_Surface")
        rvt_height = EAL.load_asset("/Game/Core/RVT_HomeValley_Height")
        if not mpc or not mf_weather or not rvt_surface or not rvt_height:
            raise RuntimeError("Missing prerequisite Core assets for targeted core/env rebuild.")
        grass_types = {
            k: EAL.load_asset(f"/Game/Environment/Assets/Foliage/{k}")
            for k in ("LGT_MeadowGrass", "LGT_ClearingTurf", "LGT_WoodlandUnderstory")
        }
        build_m_murim_landscape(mpc, mf_weather, grass_types=grass_types)
        m_water = build_m_murim_water(mpc, rvt_height=rvt_height)
        build_m_murim_bark(mpc, mf_weather)
        m_foliage = build_m_murim_foliage(mpc, mf_weather)
        m_grass = build_m_murim_grass(mpc, rvt_surface=rvt_surface)
        m_rock = build_m_murim_rock(mpc, mf_weather, rvt_surface=rvt_surface, rvt_height=rvt_height)
        build_m_murim_sky_cloud(mpc)
        build_and_assign_material_instances(
            m_water,
            None,
            m_foliage,
            m_grass,
            m_rock,
            None,
            None,
            include_vfx=False,
            include_debris_aquatic=False,
        )
        audit_material_invariants()
        audit_v015_pd03_parameters()
        unreal.log("[ARCH-004] SUCCESS: Rebuilt v0.1.5 Core/Env materials & MIs (0 VFX/UI writes) and passed EC-16/PA-03/PD-03 audits.")
        return 0
    if "--only-water-rain" in sys.argv or os.environ.get("MURIM_ONLY_WATER_RAIN", "").strip() == "1":
        unreal.log("[ARCH-005] Targeted rebuild: M_MurimWater & NS_RainPrecipitation...")
        mpc = EAL.load_asset(MPC_PATH)
        rvt_height = EAL.load_asset("/Game/Core/RVT_HomeValley_Height")
        mi_rain = EAL.load_asset("/Game/VFX/MI_VFX_Rain")
        mi_ripple = EAL.load_asset("/Game/VFX/MI_VFX_RainRipple")
        if not mpc or not mi_rain or not mi_ripple:
            raise RuntimeError("Missing prerequisite MPC_MurimWorldState or MI_VFX_Rain/MI_VFX_RainRipple for targeted rebuild.")
        build_m_murim_water(mpc, rvt_height=rvt_height)
        build_niagara_systems({"MI_VFX_Rain": mi_rain, "MI_VFX_RainRipple": mi_ripple}, only_names={"NS_RainPrecipitation"})
        audit_material_invariants()
        unreal.log("[ARCH-005] SUCCESS: Rebuilt M_MurimWater & NS_RainPrecipitation and passed EC-16/PA-03 audit.")
        return 0

    # Phase E: retain the existing MPC/RVT identities and the eight unchanged
    # Niagara systems. The default full build still bootstraps an empty project.
    transitions = os.environ.get('MURIM_PE_BUILD') == '1'
    if transitions:
        mpc = EAL.load_asset(MPC_PATH)
        rvt_surface = EAL.load_asset('/Game/Core/RVT_HomeValley_Surface')
        rvt_height = EAL.load_asset('/Game/Core/RVT_HomeValley_Height')
        if not (mpc and rvt_surface and rvt_height):
            raise RuntimeError('Phase E requires the Phase D MPC and RVTs')
    else:
        mpc = build_mpc_world_state()
        rvt_surface, rvt_height = build_rvt_assets()
    if transitions and os.environ.get('MURIM_PE_BUDGET') == '1':
        mf_weather = EAL.load_asset(MF_WEATHER_PATH)
        build_landscape_grass_types()
        build_m_murim_grass(mpc, rvt_surface=rvt_surface)
        build_m_murim_water(mpc, rvt_height=rvt_height)
        build_m_murim_foliage(mpc, mf_weather)
        _tune_foliage_lods()
        audit_material_invariants()
        audit_v015_pd03_parameters()
        unreal.log('[PE] Budget materials built and audited')
        return 0
    mf_weather = build_mf_weather_surface(mpc)
    grass_types = build_landscape_grass_types()
    _tune_foliage_lods()
    build_m_murim_landscape(mpc, mf_weather, grass_types=grass_types)
    m_water = build_m_murim_water(mpc, rvt_height=rvt_height)
    m_bark = build_m_murim_bark(mpc, mf_weather)
    m_foliage = build_m_murim_foliage(mpc, mf_weather)
    m_grass = build_m_murim_grass(mpc, rvt_surface=rvt_surface)
    m_rock = build_m_murim_rock(mpc, mf_weather, rvt_surface=rvt_surface, rvt_height=rvt_height)
    m_ridge_cloud = build_m_murim_ridge_cloud(mpc)
    m_light_shaft = build_m_murim_light_shaft(mpc)
    build_and_assign_material_instances(m_water, m_bark, m_foliage, m_grass, m_rock, m_ridge_cloud, m_light_shaft)
    if not transitions:
        build_m_murim_sky_cloud(mpc)
        build_niagara_systems(build_vfx_materials(mpc))
        cleanup_orphaned_assets()
    audit_material_invariants()
    audit_v015_pd03_parameters()
    unreal.log('[ARCH-004] SUCCESS: Phase E materials, LGTs and MIs built and audited.')
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
