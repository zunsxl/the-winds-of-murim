"""City copies of the shared particle systems. The originals stay as they are.

Rain and snow become fine and faint. Petals, leaves, smoke, steam, incense and dust take the light of the scene: the
shared sprites are unlit, so they glow white at night and in dark rooms.
"""
from __future__ import annotations

import hashlib
import json

import unreal as ue

from ue_util import FALLBACKS, assets, create, exists, load, log, props, save

MOTION = "/Game/Environment/Shuangjin/Motion/"
VFX = "/Game/VFX/"
# system: (builder kind, shared material instance, parameters, second material, particles)
FALLING = {
    "RainPrecipitation": ("RainWithRipples", MOTION + "MI_SJ_Weather_Rain",
                          {"NearFadeStartCm": 400.0, "NearFadeEndCm": 780.0, "SpriteSizeScale": .30, "OpacityScale": .26,
                           "AlphaBoost": 1.0}, "Nothing", 11000),
    "SnowPrecipitation": ("Snow", MOTION + "MI_SJ_Weather_Snow",
                          {"NearFadeStartCm": 250.0, "NearFadeEndCm": 800.0, "SpriteSizeScale": .20, "OpacityScale": .62,
                           "AlphaBoost": 1.0}, None, 12000),
}
# system: (builder kind, texture, tint, particles). Cut-out sprites on a 2 x 2 sheet.
LEAVES = {
    "SpringBlossomPetals": ("BlossomPetals2x2SubUV", VFX + "T_VFX_BlossomPetal_D", (.86, .80, .80), 900),
    "AutumnLeaves": ("AutumnLeaves2x2SubUV", VFX + "T_VFX_AutumnLeaf_D", (.9, .9, .9), 900),
}
# local kind: (texture, tint, opacity, particles). Soft sprites lit from all sides.
WISPS = {
    "Chimney": (VFX + "T_VFX_MistWisp_D", (.42, .43, .45), .30, 96),
    "Cooking": (VFX + "T_VFX_MistWisp_D", (.80, .82, .84), .22, 256),
    "Incense": (VFX + "T_VFX_MistWisp_D", (.62, .64, .68), .16, 48),
    "Dust": (VFX + "T_VFX_SunlitMote_D", (.70, .66, .58), .10, 64),
}
edit = ue.MaterialEditingLibrary


def built(name, recipe, make):
    """Rebuild a system only when its recipe changes. make() returns (primary material, second material)."""
    path, digest = f"{FALLBACKS}/NS_City{name}", hashlib.sha256(json.dumps(["r3", recipe]).encode()).hexdigest()[:16]
    if exists(path) and assets.get_metadata_tag(load(path), "SJXSource") == digest:
        return load(path)
    kind, first, second, count = make()
    system = ue.MurimVfxBuilderLibrary.build_weather_niagara_system(path, kind, first, second, count)
    if system is None:
        raise RuntimeError(f"NS_City{name} did not build")
    assets.set_metadata_tag(system, "SJXSource", digest)
    save(system)
    log(f"built NS_City{name}")
    return system


def weather_material():
    """Keep the sprite animation, but clip precipitation against this map's baked roof heights."""
    from tools.shuangjin.surface import shelter

    path = f"{FALLBACKS}/M_CityWeatherSprites"
    roof = load(f"{shelter.TEX}/{shelter.NAME}")
    # The legacy material projects through ShelterBoundsMinMax and decodes a coverage bit and two height bytes.
    # T_SJ_Shelter is a square centred at the world origin. Its red channel is signed world Z in centimetres.
    kernels = {
        "Roof footprint": f"return P.xy / {shelter.SPAN} + .5;",
        "Shuangjin exposure": f"if (any(abs(P.xy) >= {shelter.SPAN / 2})) return 1.;\n"
                              "return smoothstep(0., 2., P.z - DryMask.r);",
    }
    master = load(path) if exists(path) else assets.duplicate_asset(MOTION + "M_SJ_WeatherSprites", path)
    if master is None:
        raise RuntimeError(f"Could not create {path}")
    nodes = edit.get_material_expressions(master)
    taps = [n for n in nodes if isinstance(n, ue.MaterialExpressionTextureSample)
            and (tex := n.get_editor_property("texture")) and tex.get_name() in ("T_Shuangjin_Mask_InteriorDry", shelter.NAME)]
    if len(taps) != 1:
        raise RuntimeError(f"{path}: expected one shelter texture, found {len(taps)}")
    changed = taps[0].get_editor_property("texture") != roof
    if changed:
        props(taps[0], texture=roof, sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for name, code in kernels.items():
        matches = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom) and n.get_editor_property("description") == name]
        if len(matches) != 1:
            raise RuntimeError(f"{path}: expected one {name} node, found {len(matches)}")
        if matches[0].get_editor_property("code") != code:
            props(matches[0], code=code)
            changed = True
    if changed:
        edit.recompile_material(master)
        if edit.get_statistics(master).num_pixel_shader_instructions <= 0:
            raise RuntimeError(f"{path}: no compiled shader")
        save(master)
    return master


def tuned(name, source, values, parent):
    path = f"{FALLBACKS}/MI_City{name}"
    material = load(path) if exists(path) else assets.duplicate_asset(source, path)
    if material is None:
        raise RuntimeError(f"Could not create {path}")
    edit.set_material_instance_parent(material, parent)
    if material.get_editor_property("parent") != parent:
        raise RuntimeError(f"{path}: failed to bind the city precipitation material")
    for key, value in values.items():
        edit.set_material_instance_scalar_parameter_value(material, key, value)
        if abs(edit.get_material_instance_scalar_parameter_value(material, key) - value) > 1e-4:
            raise RuntimeError(f"{source} has no parameter {key}")
    edit.update_material_instance(material)
    save(material)
    return material


def lit(name, texture, tint, opacity=None):
    """opacity None makes a cut-out sprite from a 2 x 2 sheet, a number a soft one with that strength."""
    mat = create(FALLBACKS, "M_City" + name, ue.Material, ue.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    soft = opacity is not None
    props(mat, blend_mode=ue.BlendMode.BLEND_TRANSLUCENT if soft else ue.BlendMode.BLEND_MASKED, two_sided=True,
          shading_model=ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    if soft:
        props(mat, translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    else:
        props(mat, opacity_mask_clip_value=.4)
    edit.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)

    def node(cls, x, y, **fields):
        made = edit.create_material_expression(mat, cls, x, y)
        props(made, **fields)
        return made

    def times(a, pin_a, b, pin_b, y):
        made = node(ue.MaterialExpressionMultiply, -150, y)
        edit.connect_material_expressions(a, pin_a, made, "A")
        edit.connect_material_expressions(b, pin_b, made, "B")
        return made

    sample = ue.MaterialExpressionTextureSampleParameter2D if soft else ue.MaterialExpressionTextureSampleParameterSubUV
    sprite = node(sample, -600, 0, parameter_name="Sprite", texture=load(texture))
    shade = node(ue.MaterialExpressionConstant3Vector, -600, 250, constant=ue.LinearColor(*tint, 1))
    colour = shade if soft else times(sprite, "RGB", shade, "", 60)
    edit.connect_material_property(colour, "", ue.MaterialProperty.MP_BASE_COLOR)
    edit.connect_material_property(node(ue.MaterialExpressionConstant, -150, 260, r=.9), "", ue.MaterialProperty.MP_ROUGHNESS)
    if soft:
        life = node(ue.MaterialExpressionParticleColor, -600, 420)
        strength = node(ue.MaterialExpressionConstant, -600, 560, r=opacity)
        fade = times(times(sprite, "A", life, "A", 380), "", strength, "", 480)
        edit.connect_material_property(fade, "", ue.MaterialProperty.MP_OPACITY)
    else:
        edit.connect_material_property(sprite, "A", ue.MaterialProperty.MP_OPACITY_MASK)
    edit.recompile_material(mat)
    save(mat)
    return mat


def nothing():
    """The builder always adds ripples at the foot of its box, which hangs in the air above low ground. Draw none."""
    if exists(f"{FALLBACKS}/M_CityNothing"):
        return load(f"{FALLBACKS}/M_CityNothing")
    mat = create(FALLBACKS, "M_CityNothing", ue.Material, ue.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    props(mat, blend_mode=ue.BlendMode.BLEND_MASKED, shading_model=ue.MaterialShadingModel.MSM_UNLIT)
    edit.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)
    zero = edit.create_material_expression(mat, ue.MaterialExpressionConstant, -200, 0)
    props(zero, r=0.0)
    edit.connect_material_property(zero, "", ue.MaterialProperty.MP_OPACITY_MASK)
    edit.recompile_material(mat)
    save(mat)
    return mat


def build_all():
    """{shared weather system name or local kind: city system}."""
    out = {}
    weather = weather_material()
    for name, (kind, source, values, second, count) in FALLING.items():
        out[name] = built(name, (FALLING[name], weather.get_path_name()),
                          lambda: (kind, tuned(name, source, values, weather), nothing() if second else None, count))
    for name, (kind, texture, tint, count) in LEAVES.items():
        out[name] = built(name, LEAVES[name], lambda: (kind, lit(name, texture, tint), None, count))
    for name, (texture, tint, opacity, count) in WISPS.items():
        out[name] = built(name, WISPS[name], lambda: ("SJ_" + name, lit(name, texture, tint, opacity), None, count))
    return out
