"""City copies of the shared particle systems. The originals stay as they are.

Rain and snow become fine and faint. Petals, leaves, smoke, steam, incense and dust take the light of the scene: the
shared sprites are unlit, so they glow white at night and in dark rooms.
"""
from __future__ import annotations

import hashlib
import json
import math

import unreal as ue

from ue_util import FALLBACKS, assets, create, exists, load, log, props, save

MOTION = "/Game/Environment/Shuangjin/Motion/"
VFX = "/Game/VFX/"
# system: (builder kind, shared material instance, parameters, second material, particles)
FALLING = {
    "RainPrecipitation": ("RainOnly", MOTION + "MI_SJ_Weather_Rain",
                          {"NearFadeStartCm": 220.0, "NearFadeEndCm": 620.0, "SpriteSizeScale": .62, "OpacityScale": .72,
                           "AlphaBoost": 1.0}, None, 11000),
    "SnowPrecipitation": ("Snow", MOTION + "MI_SJ_Weather_Snow",
                          {"NearFadeStartCm": 250.0, "NearFadeEndCm": 800.0, "SpriteSizeScale": .20, "OpacityScale": .62,
                           "AlphaBoost": 1.0}, None, 12000),
}
# Ambient weather systems reparented to M_CityWeatherSprites so Crossings never loads duplicate M_SJ_WeatherSprites.
AMBIENT = {
    "ValleyMist": ("Mist", MOTION + "MI_SJ_Weather_Mist", {}, 500),
    "SunlitMotes": ("SunlitMotes", MOTION + "MI_SJ_Weather_SunlitMote", {}, 900),
    "Fireflies": ("Fireflies", MOTION + "MI_SJ_Weather_Firefly", {}, 450),
}
# system: (builder kind, texture, tint, particles). Cut-out sprites on a 2 x 2 sheet.
LEAVES = {
    "SpringBlossomPetals": ("BlossomPetals2x2SubUV", VFX + "T_VFX_BlossomPetal_D", (.86, .80, .80), 900),
    "AutumnLeaves": ("AutumnLeaves2x2SubUV", VFX + "T_VFX_AutumnLeaf_D", (.9, .9, .9), 140),
}
# local kind: (texture, tint, opacity, particles). Soft sprites lit from all sides.
WISPS = {
    "Chimney": (VFX + "T_VFX_MistWisp_D", (.42, .43, .45), .30, 96),
    "Cooking": (VFX + "T_VFX_MistWisp_D", (.80, .82, .84), .22, 256),
    "Incense": (VFX + "T_VFX_MistWisp_D", (.62, .64, .68), .16, 48),
    "Dust": (VFX + "T_VFX_SunlitMote_D", (.70, .66, .58), .10, 64),
}
# Local rain splash ripples: (builder kind, MI suffix, source MI, overrides, particles).
SPLASH = {
    "Splash": ("SJ_Splash", "RainRipple", VFX + "MI_VFX_RainRipple", {}, 96),
}
RETIRED_ENGINE_ASSETS = (
    "M_CityLeaves", "M_CityPetals", "M_CityAutumnLeaves", "M_CitySpringBlossomPetals",
    "M_CityChimney", "M_CityCooking", "M_CityIncense", "M_CityDust", "M_CityNothing",
    "MI_CityRain", "NS_CityLeaves", "NS_CityPetals", "NS_CityRain", "M_StandIn",
)
edit = ue.MaterialEditingLibrary

# RainStreaks already travels and aligns with the gust. Trim along its long
# axis in the pixel shader so the thin cross-section survives at 1080p.
# Keep the incoming alpha (including the roof clip) and lit material intact.
RAIN_NODE = "Shuangjin rain glint"
# Static switch keeps EAVE_NODE (4x 4K R16F shelter fetches) and SceneDepth completely dead-code-eliminated
# from non-rain sprites (32m ValleyMist billboards, Snow, SunlitMotes, Fireflies).
RAIN_SWITCH_PARAM = "EnableRainGlint"
# 1 just outside the edge of a roof and up to 6 m below it, read from the same baked heights as the clip.
EAVE_NODE = "Shuangjin eave line"
EAVE_CODE = """
float over = 0.0;
const float2 reach[4] = {float2(38.0, 16.0), float2(-16.0, 38.0), float2(-38.0, -16.0), float2(16.0, -38.0)};
[unroll] for (int i = 0; i < 4; ++i) {
    float lift = Roof.SampleLevel(RoofSampler, (P.xy + reach[i]) / SPAN + 0.5, 0.0).r - P.z;
    over = max(over, smoothstep(15.0, 45.0, lift) * (1.0 - smoothstep(450.0, 650.0, lift)));
}
return over;"""
RAIN_CODE = """
DropLight = SourceLight;
if (UseRain < 0.5) return SourceAlpha;

// A larger random sprite needs a shorter fraction of its 340 cm strip.
// Increasing V points back along the velocity. Leave a softer trailing end.
float span = lerp(0.41, 0.245, saturate(DropSeed));
float along = (StripUV.y - 0.59) / span;
float body = smoothstep(-0.29, -0.07, along) * (1.0 - smoothstep(0.05, 0.71, along));

// Let individual droplets catch one brief glint during the fall. Age and
// seed belong to the drop, so all variation stops when Niagara pauses.
float peak = 0.30 + 0.46 * frac(DropSeed * 11.7 + 0.17);
float flash = 1.0 - smoothstep(0.015, 0.145, abs(DropAge - peak));
float core = 1.0 - smoothstep(0.03, 0.35, abs(along));

// Water gathers along an eave and leaves it in heavier drops. Elsewhere one
// drop in three is large enough to follow, and the rest are a faint veil.
float heavy = max(saturate(Eave), step(frac(DropSeed * 5.37 + 0.11), 0.34));
DropLight *= 0.20 + 0.36 * core * max(flash, 0.6 * saturate(Eave));

// Against open air, keep only a trace. Allow the stroke over nearby timber.
// Both depths are view-space cm. Never sample scene colour or add light.
float gap = max(BackdropZ - DropZ, 0.0);
body *= lerp(0.30, 1.0, heavy) * (1.0 - 0.94 * smoothstep(1200.0, 5200.0, gap));
// The core of the strip is a few millimetres wide. Fill its soft sides in
// front of a near surface, so that a drop covers a pixel at 1080 lines too.
// Close to the eye the core is wide enough by itself.
// Keep the roof clip and the two ends of the existing opacity ramp exact.
float backed = 1.0 - smoothstep(900.0, 2600.0, gap);
float fill = 1.0 + backed * heavy * lerp(0.15, 1.0, smoothstep(600.0, 1400.0, DropZ)) * (0.8 + 1.6 * core + 1.2 * saturate(Eave));
SourceAlpha = 1.0 - pow(1.0 - saturate(SourceAlpha), fill);
return SourceAlpha * body;"""


def rain_source(nodes, cls, parameter=None):
    for node in nodes:
        if isinstance(node, cls) and (not parameter or str(node.get_editor_property("parameter_name")) == parameter):
            return node
    raise RuntimeError(f"Missing rain input: {parameter or cls.__name__}")


def upstream(master, root):
    """Every node that feeds this one. Opacity and emission can both be multiplies, so follow the connections."""
    todo, seen = [root], set()
    while todo:
        node = todo.pop()
        if node and node not in seen:
            seen.add(node)
            todo.extend(edit.get_inputs_for_material_expression(master, node))
    return seen


def check_rain_sources(master, nodes, sources, coverage, radiance):
    """The alpha must still carry the roof clip and depth fade, and the light its boost and seed."""
    mask, glow = upstream(master, coverage), upstream(master, radiance)
    clips = {n.get_editor_property("description") for n in mask if isinstance(n, ue.MaterialExpressionCustom)}
    fade = rain_source(nodes, ue.MaterialExpressionDepthFade)
    boost = rain_source(nodes, ue.MaterialExpressionScalarParameter, "EmissiveBoost")
    if (not {fade, sources["UseRain"], sources["DropAge"], sources["DropZ"]} <= mask
            or not {"Roof footprint", "Shuangjin exposure"} <= clips
            or fade in glow or not {boost, sources["DropSeed"]} <= glow):
        raise RuntimeError("Broken rain source inputs")


def rain_switches(nodes):
    return [n for n in nodes if isinstance(n, ue.MaterialExpressionStaticSwitchParameter)
            and str(n.get_editor_property("parameter_name")) == RAIN_SWITCH_PARAM]


def check_rain_outputs(master, field, installed, nodes):
    """One glint node feeds a pair of EnableRainGlint static switches driving opacity and emissive."""
    opacity, emission = ue.MaterialProperty.MP_OPACITY, ue.MaterialProperty.MP_EMISSIVE_COLOR
    op_node = edit.get_material_property_input_node(master, opacity)
    em_node = edit.get_material_property_input_node(master, emission)
    switches = rain_switches(nodes)
    if (installed != [field] or len(switches) != 2 or op_node == em_node
            or op_node not in switches or em_node not in switches
            or op_node.get_editor_property("default_value") is not False
            or em_node.get_editor_property("default_value") is not False):
        raise RuntimeError("Duplicated or disconnected rain glint")
    field_inputs = list(edit.get_inputs_for_material_expression(master, field))
    op_inputs = list(edit.get_inputs_for_material_expression(master, op_node))
    em_inputs = list(edit.get_inputs_for_material_expression(master, em_node))
    if (len(field_inputs) < 2 or op_inputs != [field, field_inputs[0]] or em_inputs != [field, field_inputs[1]]):
        raise RuntimeError("Duplicated or disconnected rain glint")
    extra = field.get_editor_property("additional_outputs")
    if (field.get_editor_property("output_type") != ue.CustomMaterialOutputType.CMOT_FLOAT1
            or len(extra) != 1 or str(extra[0].get_editor_property("output_name")) != "DropLight"
            or extra[0].get_editor_property("output_type") != ue.CustomMaterialOutputType.CMOT_FLOAT3):
        raise RuntimeError("Broken rain glint outputs")


def pin_names(field):
    return tuple(str(pin.get_editor_property("input_name")) for pin in field.get_editor_property("inputs"))


def eave_nodes(nodes):
    return [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom)
            and n.get_editor_property("description") == EAVE_NODE]


def install_eave_line(master, nodes, field):
    """Give the glint its last pin: where this map's baked heights put the edge of a roof."""
    from tools.shuangjin.surface import shelter

    footprint, = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom)
                  and n.get_editor_property("description") == "Roof footprint"]
    place = list(edit.get_inputs_for_material_expression(master, footprint))[0]
    heights = edit.create_material_expression(master, ue.MaterialExpressionTextureObject, 560, 640)
    line = edit.create_material_expression(master, ue.MaterialExpressionCustom, 860, 640)
    if not place or not heights or not line:
        raise RuntimeError("Cannot create rain eave line")
    props(heights, texture=load(f"{shelter.TEX}/{shelter.NAME}"), sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    pins = []
    for name in ("P", "Roof"):
        pin = ue.CustomInput()
        props(pin, input_name=name)
        pins.append(pin)
    props(line, description=EAVE_NODE, code=EAVE_CODE.replace("SPAN", str(shelter.SPAN)), inputs=pins,
          output_type=ue.CustomMaterialOutputType.CMOT_FLOAT1)
    last = ue.CustomInput()
    props(last, input_name="Eave")
    props(field, inputs=[*field.get_editor_property("inputs"), last])  # the earlier pins keep their connections
    if not (edit.connect_material_expressions(place, "", line, "P")
            and edit.connect_material_expressions(heights, "", line, "Roof")
            and edit.connect_material_expressions(line, "", field, "Eave")):
        raise RuntimeError("Cannot connect rain eave line")


def check_eave_line(master, nodes, line):
    from tools.shuangjin.surface import shelter

    found = eave_nodes(nodes)
    heights = [n for n in edit.get_inputs_for_material_expression(master, line)
               if isinstance(n, ue.MaterialExpressionTextureObject)] if found == [line] else []
    if (len(heights) != 1 or pin_names(line) != ("P", "Roof")
            or heights[0].get_editor_property("texture") != load(f"{shelter.TEX}/{shelter.NAME}")
            or line.get_editor_property("code") != EAVE_CODE.replace("SPAN", str(shelter.SPAN))):
        raise RuntimeError("Broken rain eave inputs")


def check_rain_inputs(master, nodes, field, sources):
    """The pins keep their order, and the only scene depth in the graph feeds the last but one."""
    names = ("SourceAlpha", "SourceLight", *sources, "BackdropZ", "Eave")
    depth = [n for n in nodes if isinstance(n, ue.MaterialExpressionSceneDepth)]
    pins = pin_names(field)
    inputs = list(edit.get_inputs_for_material_expression(master, field))
    if (pins != names or len(inputs) != len(names) or not all(inputs)
            or inputs[2:-2] != list(sources.values()) or field in inputs
            or depth != [inputs[-2]] or any(edit.get_inputs_for_material_expression(master, inputs[-2]))):
        raise RuntimeError("Broken rain glint inputs")
    check_eave_line(master, nodes, inputs[-1])
    check_rain_sources(master, nodes, sources, inputs[0], inputs[1])


def connect_rain(master, alpha, light, pin=""):
    if not (edit.connect_material_property(alpha, "", ue.MaterialProperty.MP_OPACITY)
            and edit.connect_material_property(light, pin, ue.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Cannot connect rain outputs")


def install_rain_switches(master, field, alpha, light, alpha_pin="", light_pin=""):
    """Gate the rain glint behind EnableRainGlint so non-rain sprites compile out Eave and SceneDepth."""
    sw_alpha = edit.create_material_expression(master, ue.MaterialExpressionStaticSwitchParameter, 1380, 140)
    sw_light = edit.create_material_expression(master, ue.MaterialExpressionStaticSwitchParameter, 1380, 320)
    if not sw_alpha or not sw_light:
        raise RuntimeError("Cannot create rain glint static switches")
    props(sw_alpha, parameter_name=RAIN_SWITCH_PARAM, default_value=False)
    props(sw_light, parameter_name=RAIN_SWITCH_PARAM, default_value=False)
    if not (edit.connect_material_expressions(field, "", sw_alpha, "True")
            and edit.connect_material_expressions(alpha, alpha_pin, sw_alpha, "False")
            and edit.connect_material_expressions(field, "DropLight", sw_light, "True")
            and edit.connect_material_expressions(light, light_pin, sw_light, "False")):
        raise RuntimeError("Cannot connect rain glint static switches")
    connect_rain(master, sw_alpha, sw_light)


def install_rain_glint(master, nodes, alpha, light, sources):
    """Put the glint node and EnableRainGlint static switches between existing inputs and the material."""
    opacity, emission = ue.MaterialProperty.MP_OPACITY, ue.MaterialProperty.MP_EMISSIVE_COLOR
    backdrop = edit.create_material_expression(master, ue.MaterialExpressionSceneDepth, 860, 460)
    if not backdrop:
        raise RuntimeError("Cannot create rain backdrop depth")
    connections = {"SourceAlpha": alpha, "SourceLight": light, **sources, "BackdropZ": backdrop}
    labels = {"SourceAlpha": edit.get_material_property_input_node_output_name(master, opacity),
              "SourceLight": edit.get_material_property_input_node_output_name(master, emission)}
    pins = []
    for name in connections:
        pin = ue.CustomInput()
        props(pin, input_name=name)
        pins.append(pin)
    result = ue.CustomOutput()
    props(result, output_name="DropLight", output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
    field = edit.create_material_expression(master, ue.MaterialExpressionCustom, 1120, 160)
    if not field:
        raise RuntimeError("Cannot create rain glint")
    props(field, description=RAIN_NODE, code=RAIN_CODE, inputs=pins, additional_outputs=[result],
          output_type=ue.CustomMaterialOutputType.CMOT_FLOAT1)
    for name, node in connections.items():
        if not edit.connect_material_expressions(node, labels.get(name, ""), field, name):
            raise RuntimeError(f"Cannot connect rain input {name}")
    install_eave_line(master, nodes, field)
    install_rain_switches(master, field, alpha, light, labels["SourceAlpha"], labels["SourceLight"])


def rain_glint(master, nodes, *, verify=False):
    """Wrap the two existing outputs once. Code edits reuse the original connections. True when the graph changed."""
    alpha = edit.get_material_property_input_node(master, ue.MaterialProperty.MP_OPACITY)
    light = edit.get_material_property_input_node(master, ue.MaterialProperty.MP_EMISSIVE_COLOR)
    if not alpha or not light:
        raise RuntimeError("Missing precipitation opacity or emissive input")
    sources = {
        "UseRain": rain_source(nodes, ue.MaterialExpressionScalarParameter, "UseRainMPC"),
        "StripUV": rain_source(nodes, ue.MaterialExpressionTextureCoordinate),
        "DropSeed": rain_source(nodes, ue.MaterialExpressionParticleRandom),
        "DropAge": rain_source(nodes, ue.MaterialExpressionParticleRelativeTime),
        "DropZ": rain_source(nodes, ue.MaterialExpressionPixelDepth),
    }
    installed = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom)
                 and n.get_editor_property("description") == RAIN_NODE]
    if installed:
        field = installed[0]
        # Upgrade a graph saved before the eave line or before the EnableRainGlint static switches.
        if not verify and alpha == field and light == field and not rain_switches(nodes):
            src_alpha, src_light = list(edit.get_inputs_for_material_expression(master, field))[:2]
            src_pins = []
            for pin_obj in list(field.get_editor_property("inputs"))[:2]:
                out_name = ""
                try:
                    expr_in = pin_obj.get_editor_property("input")
                    out_name = str(expr_in.get_editor_property("output_name") or "") if expr_in else ""
                except Exception:
                    out_name = ""
                src_pins.append(out_name)
            alpha_pin, light_pin = (src_pins + ["", ""])[:2]
            if pin_names(field)[-1:] == ("BackdropZ",) and not eave_nodes(nodes):
                connect_rain(master, src_alpha, src_light, light_pin)
                install_eave_line(master, nodes, field)
            props(field, code=RAIN_CODE)
            install_rain_switches(master, field, src_alpha, src_light, alpha_pin, light_pin)
            return True
        check_rain_outputs(master, field, installed, nodes)
        check_rain_inputs(master, nodes, field, sources)
        if field.get_editor_property("code") == RAIN_CODE:
            return False
        if verify:
            raise RuntimeError("Stale rain glint code")
        props(field, code=RAIN_CODE)
        return True

    if verify or alpha == light or any(isinstance(n, ue.MaterialExpressionSceneDepth) for n in nodes):
        raise RuntimeError("Missing or unrecognised rain glint")
    check_rain_sources(master, nodes, sources, alpha, light)
    install_rain_glint(master, nodes, alpha, light, sources)
    return True


def built(name, recipe, make):
    """Rebuild a system only when its recipe changes. make() returns (primary material, second material)."""
    path, digest = f"{FALLBACKS}/NS_City{name}", hashlib.sha256(json.dumps(["r6", recipe]).encode()).hexdigest()[:16]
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


def _retarget_shelter_material(source, dest_name):
    """Duplicate a shared shelter-clipped material and retarget it from T_Shuangjin_Mask_InteriorDry to T_SJ_Shelter."""
    from tools.shuangjin.surface import shelter

    path = f"{FALLBACKS}/{dest_name}"
    roof = load(f"{shelter.TEX}/{shelter.NAME}")
    # The legacy material projects through ShelterBoundsMinMax and decodes a coverage bit and two height bytes.
    # T_SJ_Shelter is a square centred at the world origin. Its red channel is signed world Z in centimetres.
    kernels = {
        "Roof footprint": f"return P.xy / {shelter.SPAN} + .5;",
        "Shuangjin exposure": f"if (any(abs(P.xy) >= {shelter.SPAN / 2})) return 1.;\n"
                              "return smoothstep(0., 2., P.z - DryMask.r);",
    }
    master = load(path) if exists(path) else assets.duplicate_asset(source, path)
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
    # Crossings spawns zero ribbon systems; clearing ribbon usage drops half of its vertex-factory PSO permutations.
    if master.get_editor_property("used_with_niagara_ribbons") is True:
        props(master, used_with_niagara_ribbons=False)
        changed = True
    for name, code in kernels.items():
        matches = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom) and n.get_editor_property("description") == name]
        if len(matches) != 1:
            raise RuntimeError(f"{path}: expected one {name} node, found {len(matches)}")
        if matches[0].get_editor_property("code") != code:
            props(matches[0], code=code)
            changed = True
    return master, path, nodes, changed


def weather_material():
    """Keep the sprite animation, but clip precipitation against this map's baked roof heights."""
    master, path, nodes, changed = _retarget_shelter_material(MOTION + "M_SJ_WeatherSprites", "M_CityWeatherSprites")
    if rain_glint(master, nodes) or changed:
        edit.recompile_material(master)
        rain_glint(master, edit.get_material_expressions(master), verify=True)
        if edit.get_statistics(master).num_pixel_shader_instructions <= 0:
            raise RuntimeError(f"{path}: no compiled shader")
        save(master)
    return master


def splash_material():
    """Duplicate M_VFX_RainSplashRipple and clip splash ripples against T_SJ_Shelter."""
    master, path, _, changed = _retarget_shelter_material(VFX + "M_VFX_RainSplashRipple", "M_CityRainSplashRipple")
    if changed:
        edit.recompile_material(master)
        if edit.get_statistics(master).num_pixel_shader_instructions <= 0:
            raise RuntimeError(f"{path}: no compiled shader")
        save(master)
    return master


def tuned(name, source, values, parent, switches=None):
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
    for key, value in (switches or {}).items():
        edit.set_material_instance_static_switch_parameter_value(material, key, bool(value))
        if bool(edit.get_material_instance_static_switch_parameter_value(material, key)) != bool(value):
            raise RuntimeError(f"{path}: failed to set static switch {key}")
    edit.update_material_instance(material)
    save(material)
    return material


def _build_lit_sprite(name, texture, soft, *, folder=FALLBACKS, tint=None, opacity=None, particle_light=False):
    """Shared graph builder for fixed-constant (`lit`) and parameterized (`lit_master`) sprite materials."""
    mat = create(folder, "M_City" + name, ue.Material, ue.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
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
    if tint is None:
        shade = node(ue.MaterialExpressionVectorParameter, -600, 250, parameter_name="Tint",
                     default_value=ue.LinearColor(1.0, 1.0, 1.0, 1.0))
    else:
        shade = node(ue.MaterialExpressionConstant3Vector, -600, 250, constant=ue.LinearColor(*tint, 1))
    colour = shade if soft else times(sprite, "RGB", shade, "", 60)
    edit.connect_material_property(colour, "", ue.MaterialProperty.MP_BASE_COLOR)
    edit.connect_material_property(node(ue.MaterialExpressionConstant, -150, 260, r=.9), "", ue.MaterialProperty.MP_ROUGHNESS)
    if soft:
        life = node(ue.MaterialExpressionParticleColor, -600, 420)
        if particle_light and not edit.connect_material_property(life, "RGB", ue.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("Cannot bind runoff glints")
        if opacity is None:
            strength = node(ue.MaterialExpressionScalarParameter, -600, 560, parameter_name="Opacity", default_value=.25)
        else:
            strength = node(ue.MaterialExpressionConstant, -600, 560, r=opacity)
        fade = times(times(sprite, "A", life, "A", 380), "", strength, "", 480)
        edit.connect_material_property(fade, "", ue.MaterialProperty.MP_OPACITY)
    else:
        edit.connect_material_property(sprite, "A", ue.MaterialProperty.MP_OPACITY_MASK)
    edit.recompile_material(mat)
    save(mat)
    return mat


def lit(name, texture, tint, opacity=None, *, folder=FALLBACKS, particle_light=False):
    """opacity None makes a cut-out sprite from a 2 x 2 sheet, a number a soft one with that strength."""
    return _build_lit_sprite(name, texture, opacity is not None, folder=folder, tint=tint,
                             opacity=opacity, particle_light=particle_light)


RUNOFF_FOLDER = "/Game/VFX/Crossings"
RUNOFF_SYSTEM = RUNOFF_FOLDER + "/NS_CrossingsBankRunoff"
RUNOFF_MATERIAL = RUNOFF_FOLDER + "/M_CityBankRunoff"
RUNOFF = (VFX + "T_VFX_RainStreak_D", (.18, .22, .25), .44)


def effect_cells(rows, batch_cm):
    """Use the same ordered list of sites to bake a recipe and to populate its actor."""
    cells = {}
    for row in rows:
        if row["kind"] in ("Hearth", "Beacon"):
            continue  # separate actors
        cell = tuple(math.floor(x / batch_cm) for x in row["at"][:2])
        cells.setdefault((row["kind"], cell), []).append(row)
    return cells


def bank_outlets(rows, batch_cm, limit):
    """A mixed batch keeps its shared drain system, including its two bank sites."""
    drains = (sites for (kind, _), sites in effect_cells(rows, batch_cm).items() if kind == "Drain")
    groups = (cell[i:i + limit] for cell in drains for i in range(0, len(cell), limit))
    wall = [part for part in groups if all(r.get("owner") == "Bank wall" for r in part)]
    if len(wall) != 1 or len(wall[0]) != 5 or any("extent" in r for r in wall[0]):
        raise RuntimeError("Recheck bank outlet grouping and 30 cm bounds")
    sites = [r["at"] for r in wall[0]]
    # The retaining wall runs (2,-3), so the tray outlets face (-3,-2). Allow the small
    # setback differences between adjacent bays. Revisit the free fall if the wall turns.
    for a, b in zip(sites, sites[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if dx <= 0 or dy >= 0 or abs(3 * dx + 2 * dy) > 12:
            raise RuntimeError("Recheck bank wall orientation")
    return sites


def runoff_signature(sites):
    return hashlib.sha256(json.dumps(["bank-fall-2", RUNOFF, sites]).encode()).hexdigest()[:16]


def bank_runoff(rows, batch_cm, limit):
    """Author the always-cooked replacement. The placed map keeps the shared asset for fallback."""
    sites = bank_outlets(rows, batch_cm, limit)
    recipe = runoff_signature(sites)
    if exists(RUNOFF_SYSTEM) and exists(RUNOFF_MATERIAL):
        system = load(RUNOFF_SYSTEM)
        if assets.get_metadata_tag(system, "SJXSource") == recipe:
            return system
    material = lit("BankRunoff", *RUNOFF, folder=RUNOFF_FOLDER, particle_light=True)
    system = ue.MurimVfxBuilderLibrary.build_crossings_bank_runoff(material, [ue.Vector(*p) for p in sites])
    if not system or system.get_path_name().partition(".")[0] != RUNOFF_SYSTEM:
        raise RuntimeError("Cannot build the bank runoff system")
    assets.set_metadata_tag(system, "SJXSource", recipe)
    save(system)
    return system


def lit_master(name, default_texture, soft, *, folder=FALLBACKS):
    """Shared parameterized sprite master so multiple leaf/wisp systems reuse one shader & PSO set."""
    return _build_lit_sprite(name, default_texture, soft, folder=folder)


def lit_instance(name, parent, texture, tint, opacity=None):
    """Parameter instance of M_CityLeafSprite or M_CityWispSprite."""
    mi = create(FALLBACKS, "MI_City" + name, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    edit.set_material_instance_parent(mi, parent)
    edit.set_material_instance_texture_parameter_value(mi, "Sprite", load(texture))
    edit.set_material_instance_vector_parameter_value(mi, "Tint", ue.LinearColor(*tint, 1.0))
    if opacity is not None:
        edit.set_material_instance_scalar_parameter_value(mi, "Opacity", float(opacity))
    edit.update_material_instance(mi)
    save(mi)
    return mi


def cleanup_retired():
    """Remove unused legacy/duplicate assets under Content/Shuangjin/Engine after assembly saves."""
    removed = []
    for name in RETIRED_ENGINE_ASSETS:
        path = f"{FALLBACKS}/{name}"
        if exists(path) and assets.delete_asset(path):
            removed.append(name)
    for asset_path in list(assets.list_assets(FALLBACKS, recursive=False, include_folder=False)):
        pkg = asset_path.partition(".")[0]
        if pkg.rsplit("/", 1)[-1].startswith("MI_StandIn_") and assets.delete_asset(pkg):
            removed.append(pkg.rsplit("/", 1)[-1])
    if removed:
        log(f"removed {len(removed)} retired engine assets: {', '.join(removed[:12])}")
    return removed


def build_all():
    """{shared weather system name or local kind: city system}."""
    out = {}
    weather = weather_material()
    for name, (kind, source, values, second, count) in FALLING.items():
        switches = {RAIN_SWITCH_PARAM: name == "RainPrecipitation"}
        out[name] = built(name, (FALLING[name], weather.get_path_name(), switches),
                          lambda n=name, k=kind, s=source, v=values, c=count, sw=switches: (
                              k, tuned(n, s, v, weather, switches=sw), None, c))
    for name, (kind, source, values, count) in AMBIENT.items():
        switches = {RAIN_SWITCH_PARAM: False}
        out[name] = built(name, (AMBIENT[name], weather.get_path_name(), switches),
                          lambda n=name, k=kind, s=source, v=values, c=count, sw=switches: (
                              k, tuned(n, s, v, weather, switches=sw), None, c))
    if LEAVES:
        leaf_master = lit_master("LeafSprite", VFX + "T_VFX_BlossomPetal_D", soft=False)
        for name, (kind, texture, tint, count) in LEAVES.items():
            out[name] = built(name, (LEAVES[name], leaf_master.get_path_name()),
                              lambda: (kind, lit_instance(name, leaf_master, texture, tint), None, count))
    if WISPS:
        wisp_master = lit_master("WispSprite", VFX + "T_VFX_MistWisp_D", soft=True)
        for name, (texture, tint, opacity, count) in WISPS.items():
            out[name] = built(name, (WISPS[name], wisp_master.get_path_name()),
                              lambda: ("SJ_" + name, lit_instance(name, wisp_master, texture, tint, opacity), None, count))
    if SPLASH:
        splash = splash_material()
        for name, (kind, mi_name, source, values, count) in SPLASH.items():
            out[name] = built(name, (SPLASH[name], splash.get_path_name()),
                              lambda k=kind, m=mi_name, s=source, v=values, c=count: (
                                  k, tuned(m, s, v, splash), None, c))
    return out
