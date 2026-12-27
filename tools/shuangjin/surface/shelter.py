"""Unreal step: bake T_SJ_Shelter, the height of the highest surface over the city, seen from straight above.

Every surface material compares its own height with this map, so whatever stands under a roof, eave, gallery or awning
stays dry and free of snow. Run after each assembly:  python tools/shuangjin/surface/run.py shelter
The map is opened and never saved. Leaves, water and effects do not count as cover.
"""
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import load_city  # noqa: E402
from tools.shuangjin.common.frame import ue as to_ue  # noqa: E402

MAP, TEX = "/Game/Maps/L_ShuangjinCrossings", "/Game/Shuangjin/Textures"
NAME, SPAN, PX, TOP = "T_SJ_Shelter", 60000.0, 4096, 16000.0
OPEN = -60000.0                                                    # nothing above
EAL, MEL, RL = ue.EditorAssetLibrary, ue.MaterialEditingLibrary, ue.RenderingLibrary
FMT = ue.TextureRenderTargetFormat
NOT_COVER = ("Plants", "Vista", "Rocks", "Water", "Boats")


def target(world, px, fmt=FMT.RTF_RGBA16F):                        # the pixel reader answers plain red for one-channel targets
    return RL.create_render_target2d(world, px, px, fmt, ue.LinearColor(OPEN, 0, 0, 1))


def store(world, rt):
    """Write a render target into the one texture asset the materials point at."""
    path = f"{TEX}/{NAME}"
    if EAL.does_asset_exist(path):
        tex = EAL.load_asset(path)
        RL.convert_render_target_to_texture2d_editor_only(world, rt, tex)
    else:
        tex = RL.render_target_create_static_texture2d_editor_only(rt, path, ue.TextureCompressionSettings.TC_HALF_FLOAT,
                                                                  ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if not isinstance(tex, ue.Texture2D) or tex.get_name() != NAME:
        raise RuntimeError(f"Could not write {path}")
    for k, v in dict(srgb=False, compression_settings=ue.TextureCompressionSettings.TC_HALF_FLOAT, never_stream=True,
                     mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS, address_x=ue.TextureAddress.TA_CLAMP,
                     address_y=ue.TextureAddress.TA_CLAMP).items():
        tex.set_editor_property(k, v)
    if not EAL.save_loaded_asset(tex, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return tex


def ensure():
    """An all-open stand-in, so the materials can be built before the city exists."""
    if not EAL.does_asset_exist(f"{TEX}/{NAME}"):
        world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        rt = target(world, 8, FMT.RTF_R16F)
        RL.clear_render_target2d(world, rt, ue.LinearColor(OPEN, 0, 0, 1))
        store(world, rt)
        ue.log("[SJS] shelter stand-in written, all open")


def filter_pass(code):
    m = ue.new_object(ue.Material, name="M_SJ_ShelterPass")
    m.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    src = MEL.create_material_expression(m, ue.MaterialExpressionTextureObjectParameter, -600, 0)
    src.set_editor_property("parameter_name", "Src")
    src.set_editor_property("texture", EAL.load_asset(f"{TEX}/{NAME}"))
    src.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    uv = MEL.create_material_expression(m, ue.MaterialExpressionTextureCoordinate, -600, 200)
    k = MEL.create_material_expression(m, ue.MaterialExpressionCustom, -200, 0)
    pins = []
    for name in ("Src", "UV"):
        p = ue.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    k.set_editor_property("inputs", pins)
    k.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    k.set_editor_property("code", code)
    MEL.connect_material_expressions(src, "", k, "Src")
    MEL.connect_material_expressions(uv, "", k, "UV")
    MEL.connect_material_property(k, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    MEL.get_statistics(m)                                          # waits for the shader
    return m


LOAD = f"int2 at = int2(UV*{PX}.);"
# Looking down with yaw 0, image right is +Y and image up is +X. Turn that into u = X, v = Y and depth into height.
HEIGHT = (f"int2 at = int2(UV.y*{PX}., (1. - UV.x)*{PX}.); float d = Src.Load(int3(at, 0)).r;"
          f"return float3(d > {TOP * 1.9:.0f}. ? {OPEN:.0f}. : {TOP:.0f}. - d, 0., 0.);")
# Opening: lose anything narrower than about 0.6 m (walls, posts, rails, ropes), keep roofs at their true outline.
RANK = LOAD + """ float r = START;
[loop] for (int y = -2; y <= 2; ++y) [loop] for (int x = -2; x <= 2; ++x)
    r = PICK(r, Src.Load(int3(clamp(at + int2(x, y), 0, %d), 0)).r);
return float3(r, 0., 0.);""" % (PX - 1)
COPY = LOAD + f" return float3(Src.Load(int3(clamp(at, 0, {PX - 1}), 0)).r, 0., 0.);"


def verify(world, rt, kept, gone):
    """Compare with the survey before anything is overwritten: houses must carry a roof, open streets must not."""
    def height(e, s):
        x, y, _ = to_ue(e, s)
        return RL.read_render_target_raw_pixel(world, rt, int((x / SPAN + .5) * PX), int((y / SPAN + .5) * PX), False).r / 100

    city = load_city()
    lots = [height(p["e"], p["s"]) - p["floor"] for p in city["lots"]]
    roofed = sum(2.2 < h < 30 for h in lots) / len(lots)
    ways = [height(e, s) - h for w in city["streets"] for e, s, h in w["points"]]
    level = sum(abs(h) < .6 for h in ways) / len(ways)
    covers = [round(height(c["e"] + c["w"] / 2, c["s"] + c["d"] / 2) - c["floor"][0], 1) for c in city["covers"]]  # corner and size
    ue.log(f"[SJS] shelter from {kept} actors, {gone} left out. Roof over {roofed:.0%} of {len(lots)} lots, "
           f"open sky over {level:.0%} of {len(ways)} street points, gallery roofs {covers} m above their floors")
    if roofed < .9 or level < .6 or min(covers) < 2:
        raise RuntimeError("The capture does not match the survey. The old shelter map stays")


def main():
    ensure()
    if not EAL.does_asset_exist(MAP):
        raise RuntimeError("The city map does not exist yet")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError("Could not open the city map")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    lib = getattr(ue, "MurimCityAssemblyLibrary", None)
    if lib is not None and hasattr(lib, "ensure_streaming_sublevels_loaded"):
        lib.ensure_streaming_sublevels_loaded(world)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    hidden, kept = [], 0
    for a in actors.get_all_level_actors():
        tags = {str(t) for t in a.tags}
        comps = a.get_components_by_class(ue.StaticMeshComponent)
        if not comps or "Berth" in a.get_class().get_name() or tags & set(NOT_COVER) or "CityWater" in tags or a.get_actor_label().startswith("NightDome"):
            hidden.append(a)
            continue
        kept += 1
        for c in comps:                                             # props normally vanish at this distance
            if isinstance(c, ue.InstancedStaticMeshComponent):
                c.set_cull_distances(0, 0)
    for a in hidden:                                                # in memory only, the map is never saved
        actors.destroy_actor(a)
    cam = actors.spawn_actor_from_class(ue.SceneCapture2D, ue.Vector(0, 0, TOP), ue.Rotator(pitch=-90, yaw=0))
    cap = cam.capture_component2d
    depth = target(world, PX, FMT.RTF_R32F)
    for k, v in dict(texture_target=depth, capture_source=ue.SceneCaptureSource.SCS_SCENE_DEPTH, capture_every_frame=False, capture_on_movement=False,
                     projection_type=ue.CameraProjectionMode.ORTHOGRAPHIC, ortho_width=SPAN).items():
        cap.set_editor_property(k, v)
    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    for _ in range(40):                                             # Nanite streams its pages over a few frames
        cap.capture_scene()
        yield
    a, b = target(world, PX), target(world, PX)
    lib = ue.MaterialLibrary
    source = depth
    for code, out in ((HEIGHT, a), (RANK.replace("START", "1e6").replace("PICK", "min"), b), (RANK.replace("START", "-1e6").replace("PICK", "max"), a)):
        mid = lib.create_dynamic_material_instance(world, filter_pass(code))
        mid.set_texture_parameter_value("Src", source)
        RL.draw_material_to_render_target(world, out, mid)
        yield
        source = out
    verify(world, a, kept, len(hidden))
    packed = target(world, PX, FMT.RTF_R16F)
    mid = lib.create_dynamic_material_instance(world, filter_pass(COPY))
    mid.set_texture_parameter_value("Src", a)
    RL.draw_material_to_render_target(world, packed, mid)
    yield
    store(world, packed)
    actors.destroy_actor(cam)
    ue.log("[SJS] shelter map saved")
