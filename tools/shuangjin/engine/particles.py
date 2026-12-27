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
    "RainPrecipitation": ("RainWithRipples", MOTION + "MI_SJ_Weather_Rain",
                          {"NearFadeStartCm": 400.0, "NearFadeEndCm": 780.0, "SpriteSizeScale": .30, "OpacityScale": .36,
                           "AlphaBoost": 1.0}, "Nothing", 11000),
    "SnowPrecipitation": ("Snow", MOTION + "MI_SJ_Weather_Snow",
                          {"NearFadeStartCm": 250.0, "NearFadeEndCm": 800.0, "SpriteSizeScale": .20, "OpacityScale": .62,
                           "AlphaBoost": 1.0}, None, 12000),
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
edit = ue.MaterialEditingLibrary

# RainStreaks already travels and aligns with the gust. Trim along its long
# axis in the pixel shader so the thin cross-section survives at 1080p.
# Keep the incoming alpha (including the roof clip) and lit material intact.
RAIN_NODE = "Shuangjin rain glint"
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
DropLight *= 0.22 + 0.45 * flash * core;

// Against open air, keep only a trace. Allow the stroke over nearby timber.
// Both depths are view-space cm. Never sample scene colour or add light.
float gap = max(BackdropZ - DropZ, 0.0);
body *= 1.0 - 0.84 * smoothstep(1800.0, 7200.0, gap);
return SourceAlpha * body;"""


def _rain_source(nodes, cls, parameter=None):
    for node in nodes:
        if isinstance(node, cls) and (not parameter or str(node.get_editor_property("parameter_name")) == parameter):
            return node
    raise RuntimeError(f"Missing rain input: {parameter or cls.__name__}")


def _upstream(master, root):
    # Opacity and emission can both be multiplies. Follow the actual connections.
    todo, seen = [root], set()
    while todo:
        node = todo.pop()
        if node and node not in seen:
            seen.add(node)
            todo.extend(edit.get_inputs_for_material_expression(master, node))
    return seen


def _check_rain_sources(master, nodes, sources, coverage, radiance):
    mask, glow = _upstream(master, coverage), _upstream(master, radiance)
    clips = {n.get_editor_property("description") for n in mask if isinstance(n, ue.MaterialExpressionCustom)}
    fade = _rain_source(nodes, ue.MaterialExpressionDepthFade)
    boost = _rain_source(nodes, ue.MaterialExpressionScalarParameter, "EmissiveBoost")
    if (not {fade, sources["UseRain"], sources["DropAge"], sources["DropZ"]} <= mask
            or not {"Roof footprint", "Shuangjin exposure"} <= clips
            or fade in glow or not {boost, sources["DropSeed"]} <= glow):
        raise RuntimeError("Broken rain source inputs")


def _check_rain_field(master, nodes, installed, light, names, sources):
    """The one installed node still carries both outputs, its pins and its own depth. Returns its inputs."""
    opacity, emission = ue.MaterialProperty.MP_OPACITY, ue.MaterialProperty.MP_EMISSIVE_COLOR
    alpha = edit.get_material_property_input_node(master, opacity)
    depth = [n for n in nodes if isinstance(n, ue.MaterialExpressionSceneDepth)]
    if (installed != [alpha] or light != alpha
            or edit.get_material_property_input_node_output_name(master, emission) != "DropLight"
            or edit.get_material_property_input_node_output_name(master, opacity) not in ("", "return")):
        raise RuntimeError("Duplicated or disconnected rain glint")
    extra = alpha.get_editor_property("additional_outputs")
    if (alpha.get_editor_property("output_type") != ue.CustomMaterialOutputType.CMOT_FLOAT1
            or len(extra) != 1 or str(extra[0].get_editor_property("output_name")) != "DropLight"
            or extra[0].get_editor_property("output_type") != ue.CustomMaterialOutputType.CMOT_FLOAT3):
        raise RuntimeError("Broken rain glint outputs")
    pins = tuple(str(pin.get_editor_property("input_name")) for pin in alpha.get_editor_property("inputs"))
    inputs = list(edit.get_inputs_for_material_expression(master, alpha))
    if (pins != names or len(inputs) != len(names) or not all(inputs)
            or inputs[2:-1] != list(sources.values()) or alpha in inputs
            or depth != [inputs[-1]] or any(edit.get_inputs_for_material_expression(master, inputs[-1]))):
        raise RuntimeError("Broken rain glint inputs")
    return inputs


def _add_rain_field(master, alpha, light, sources, names):
    """Put the glint node between the two existing outputs and the material."""
    opacity, emission = ue.MaterialProperty.MP_OPACITY, ue.MaterialProperty.MP_EMISSIVE_COLOR
    backdrop = edit.create_material_expression(master, ue.MaterialExpressionSceneDepth, 860, 460)
    if not backdrop:
        raise RuntimeError("Cannot create rain backdrop depth")
    connections = {"SourceAlpha": alpha, "SourceLight": light, **sources, "BackdropZ": backdrop}
    labels = {"SourceAlpha": edit.get_material_property_input_node_output_name(master, opacity),
              "SourceLight": edit.get_material_property_input_node_output_name(master, emission)}
    pins = []
    for name in names:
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
    if not (edit.connect_material_property(field, "", opacity)
            and edit.connect_material_property(field, "DropLight", emission)):
        raise RuntimeError("Cannot connect rain outputs")


def rain_glint(master, nodes, *, verify=False):
    """Wrap the two existing outputs once. Code edits reuse the original connections."""
    opacity = ue.MaterialProperty.MP_OPACITY
    emission = ue.MaterialProperty.MP_EMISSIVE_COLOR
    alpha = edit.get_material_property_input_node(master, opacity)
    light = edit.get_material_property_input_node(master, emission)
    if not alpha or not light:
        raise RuntimeError("Missing precipitation opacity or emissive input")

    sources = {
        "UseRain": _rain_source(nodes, ue.MaterialExpressionScalarParameter, "UseRainMPC"),
        "StripUV": _rain_source(nodes, ue.MaterialExpressionTextureCoordinate),
        "DropSeed": _rain_source(nodes, ue.MaterialExpressionParticleRandom),
        "DropAge": _rain_source(nodes, ue.MaterialExpressionParticleRelativeTime),
        "DropZ": _rain_source(nodes, ue.MaterialExpressionPixelDepth),
    }
    names = ("SourceAlpha", "SourceLight", *sources, "BackdropZ")
    depth = [n for n in nodes if isinstance(n, ue.MaterialExpressionSceneDepth)]
    installed = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom)
                 and n.get_editor_property("description") == RAIN_NODE]
    if installed:
        inputs = _check_rain_field(master, nodes, installed, light, names, sources)
        _check_rain_sources(master, nodes, sources, inputs[0], inputs[1])
        if alpha.get_editor_property("code") == RAIN_CODE:
            return False
        if verify:
            raise RuntimeError("Stale rain glint code")
        props(alpha, code=RAIN_CODE)
        return True

    if verify or depth or alpha == light:
        raise RuntimeError("Missing or unrecognised rain glint")
    _check_rain_sources(master, nodes, sources, alpha, light)
    _add_rain_field(master, alpha, light, sources, names)
    return True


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
    if rain_glint(master, nodes) or changed:
        edit.recompile_material(master)
        rain_glint(master, edit.get_material_expressions(master), verify=True)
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


def lit(name, texture, tint, opacity=None, *, folder=FALLBACKS, particle_light=False):
    """opacity None makes a cut-out sprite from a 2 x 2 sheet, a number a soft one with that strength."""
    mat = create(folder, "M_City" + name, ue.Material, ue.MaterialFactoryNew())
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
        if particle_light and not edit.connect_material_property(life, "RGB", ue.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("Cannot bind runoff glints")
        strength = node(ue.MaterialExpressionConstant, -600, 560, r=opacity)
        fade = times(times(sprite, "A", life, "A", 380), "", strength, "", 480)
        edit.connect_material_property(fade, "", ue.MaterialProperty.MP_OPACITY)
    else:
        edit.connect_material_property(sprite, "A", ue.MaterialProperty.MP_OPACITY_MASK)
    edit.recompile_material(mat)
    save(mat)
    return mat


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
