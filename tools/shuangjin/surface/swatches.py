"""Unreal step: render the materials on proof meshes in four weather states. Nothing is saved to Content.

Meshes come from swatch_meshes.py. PNGs go to Saved/Previews/surface/ue. Run through surface/run.py swatches.
"""
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import ROOT  # noqa: E402
from tools.shuangjin.surface.slots import SLOTS  # noqa: E402

SRC, OUT = ROOT / "Saved/Crossings/swatch/Meshes/Swatch", ROOT / "Saved/Previews/surface/ue"
TMP, MAT = "/Game/Shuangjin/_Swatch", "/Game/Shuangjin/Materials"
EAL = ue.EditorAssetLibrary
SIZE = (1600, 900)
LIFT = 170                                                         # yard height above the water, cm
# exposure limits, lights and collection values follow Content/Data/Crossings/Atmosphere.json
STATES = {
    "dry": dict(sun=9.4, tone=(1, .95, .87), pitch=-42, sky=1.0, ev=(.2, 2.6), mpc=dict(WindStrength=.3)),
    "rain": dict(sun=.8, tone=(.93, .97, 1), pitch=-60, sky=1.0, cloud=True, ev=(0., 2.), angle=25, mpc=dict(
        SeasonIndex=1, RainIntensity=1, Wetness=1, PuddleFill=.8, WindStrength=.8), tint=(.82, .94, .76)),
    "night": dict(sun=.12, tone=(.62, .74, 1), pitch=-35, sky=1.0, ev=(-3.6, -1.6), mpc=dict(
        SeasonIndex=2, UrbanLightWeight=1, Wetness=.7, PuddleFill=.45, WindStrength=.3), tint=(1.68, .52, .18), lamps=True),
    "snow": dict(sun=1.0, tone=(.95, .98, 1), pitch=-50, sky=1.0, cloud=True, ev=(.6, 2.6), angle=20, mpc=dict(
        SeasonIndex=3, SnowCover=1, FrostLevel=1, DeciduousBareness=.6, WindStrength=.5), tint=(.78, .74, .68)),
}
KIT = [s for s, r in SLOTS.items() if r["master"] not in ("Leaf", "Water")]
LEAVES = [s for s, r in SLOTS.items() if r["master"] == "Leaf"]


def load(p):
    a = EAL.load_asset(p)
    if a is None:
        raise RuntimeError(f"Missing {p}")
    return a


def mesh(name):
    ui = ue.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False,
                     automated_import_should_detect_type=False, mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(k, v)
    for k, v in dict(combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, build_nanite=name != "SM_SwCards",
                     convert_scene=True, transform_vertex_to_absolute=True, vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
                     normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        ui.static_mesh_import_data.set_editor_property(k, v)
    t = ue.AssetImportTask()
    for k, v in dict(filename=str(SRC / f"{name}.fbx"), destination_path=TMP, destination_name=name, automated=True, replace_existing=True,
                     save=False, options=ui, factory=ue.FbxFactory()).items():
        t.set_editor_property(k, v)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    m = load(f"{TMP}/{name}")
    for i, s in enumerate(m.get_editor_property("static_materials")):
        m.set_material(i, load(f"{MAT}/MI_{s.get_editor_property('material_slot_name')}"))
    return m


def hold_textures():
    for path in EAL.list_assets("/Game/Shuangjin/Textures"):      # a capture asks for no mips, so hold the full ones
        load(path.split(".")[0]).set_force_mip_levels_to_be_resident(900.0)


def away(at):
    """The proof scene stands outside the square that the city's shelter map covers."""
    return at[0], at[1] + 100000, at[2]


class Stage:
    def __init__(self):
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        for a in list(self.actors.get_all_level_actors()):
            self.actors.destroy_actor(a)
        for c in ("Editor.AsyncTextureCompilation 0", "r.SceneCapture.OverrideWarnings 0"):
            ue.SystemLibrary.execute_console_command(self.world, c)
        self.sun = self.spawn(ue.DirectionalLight).get_component_by_class(ue.DirectionalLightComponent)
        self.sun.set_mobility(ue.ComponentMobility.MOVABLE)
        self.sun.set_editor_property("atmosphere_sun_light", True)
        self.air = self.spawn(ue.SkyAtmosphere).get_component_by_class(ue.SkyAtmosphereComponent)
        self.sky = self.spawn(ue.SkyLight).get_component_by_class(ue.SkyLightComponent)
        self.sky.set_mobility(ue.ComponentMobility.MOVABLE)
        self.sky.set_editor_property("real_time_capture", False)   # the live capture never settles without a game viewport
        self.sky.set_editor_property("source_type", ue.SkyLightSourceType.SLS_CAPTURED_SCENE)
        self.sky.set_editor_property("lower_hemisphere_is_black", False)
        self.dome = self.overcast()
        self.camera()

    def camera(self):
        self.out = OUT
        self.cam = self.spawn(ue.SceneCapture2D)
        self.rt = ue.RenderingLibrary.create_render_target2d(self.world, *SIZE, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap = self.cam.capture_component2d
        for k, v in dict(texture_target=self.rt, capture_source=ue.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR, capture_every_frame=False,
                         capture_on_movement=False, post_process_blend_weight=1.0, always_persist_rendering_state=True, fov_angle=52.0).items():
            cap.set_editor_property(k, v)
        cap.set_editor_property("show_flag_settings", [ue.EngineShowFlagsSetting(show_flag_name=n, enabled=True) for n in (
            "PostProcessing", "SingleLayerWater", "Lighting", "Fog", "Atmosphere")])
        self.cap, self.lamps = cap, []

    def settle(self, first=90):
        for i in range(first):                                     # the capture runs at the end of an editor frame
            if i % 30 == 5:
                self.sky.recapture_sky()
            yield
        for _ in range(40):
            self.cap.capture_scene()
            yield

    def overcast(self):
        """An unlit cloud deck: brightest overhead, a third as bright at the horizon, as a real overcast sky is."""
        lib, ex = ue.MaterialEditingLibrary, ue.MaterialExpressionCustom
        m = ue.AssetToolsHelpers.get_asset_tools().create_asset("M_SwCloud", TMP, ue.Material, ue.MaterialFactoryNew())
        m.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        k = lib.create_material_expression(m, ex, 0, 0)
        k.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", "P")
        k.set_editor_property("inputs", [pin])
        k.set_editor_property("code", "float3 d = normalize(P); float c = .5*sin(d.x*5. + 2.*sin(d.y*4.)) + .5*sin(d.y*7. + d.x*3.);"
                              "return float3(.93, .98, 1.04)*(.42 + .62*saturate(d.z))*(1. + .10*c);")
        w = lib.create_material_expression(m, ue.MaterialExpressionWorldPosition, -300, 0)
        lib.connect_material_expressions(w, "", k, "P")
        lib.connect_material_property(k, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
        lib.recompile_material(m)
        ball = load("/Engine/EngineSky/SM_SkySphere")             # past the sky light's 1.5 km threshold, or it is left out of the capture
        c = self.put(ball, (0, 0, 0), scale=4000000 / ball.get_bounds().box_extent.x)
        c.set_material(0, m)
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("affect_distance_field_lighting", False)
        return c

    def spawn(self, cls, at=(0, 0, 0), yaw=0):
        return self.actors.spawn_actor_from_class(cls, ue.Vector(*at), ue.Rotator(yaw=yaw))

    def put(self, m, at, yaw=0, scale=1, mat=None, dry=0):
        a = self.spawn(ue.StaticMeshActor, away(at), yaw)
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_static_mesh(m)
        a.set_actor_scale3d(ue.Vector(*(scale if isinstance(scale, tuple) else (scale,) * 3)))
        if mat:
            for i in range(c.get_num_materials()):
                c.set_material(i, load(f"{MAT}/MI_{mat}"))
        c.set_custom_primitive_data_float(3, float(dry))
        return c

    def lamp(self, at, lumens, kelvin, radius, shadows=True):
        c = self.spawn(ue.PointLight, away(at)).light_component
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        for k, v in dict(intensity_units=ue.LightUnits.LUMENS, attenuation_radius=radius, source_radius=8.0, use_temperature=True, temperature=kelvin,
                         cast_shadows=shadows).items():
            c.set_editor_property(k, v)
        self.lamps.append((c, lumens))

    def state(self, name):
        s = STATES[name]
        self.sun.set_intensity(s["sun"])
        self.sun.set_light_color(ue.LinearColor(*s["tone"], 1))
        self.sun.set_editor_property("light_source_angle", float(s.get("angle", .6)))
        self.sun.get_owner().set_actor_rotation(ue.Rotator(pitch=s["pitch"], yaw=-122), False)
        self.sky.set_intensity(s["sky"])
        self.dome.set_visibility(bool(s.get("cloud")))
        for c, lumens in self.lamps:
            c.set_intensity(lumens if s.get("lamps") else 0.0)
        low = os.environ.get("SJS_QUALITY", "") == "low"
        pp = self.cap.get_editor_property("post_process_settings")
        for k, v in dict(auto_exposure_min_brightness=s["ev"][0], auto_exposure_max_brightness=s["ev"][1], auto_exposure_bias=0.0,
                         auto_exposure_method=ue.AutoExposureMethod.AEM_HISTOGRAM, auto_exposure_low_percent=10.0, auto_exposure_high_percent=90.0,
                         auto_exposure_speed_up=20.0, auto_exposure_speed_down=20.0,
                         dynamic_global_illumination_method=ue.DynamicGlobalIlluminationMethod.NONE if low else ue.DynamicGlobalIlluminationMethod.LUMEN,
                         reflection_method=ue.ReflectionMethod.SCREEN_SPACE if low else ue.ReflectionMethod.LUMEN, bloom_intensity=.12, vignette_intensity=0.0,
                         local_exposure_highlight_contrast_scale=.8, local_exposure_shadow_contrast_scale=.8, film_toe=.5).items():
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        self.cap.set_editor_property("post_process_settings", pp)
        world, motion = load("/Game/Core/MPC_MurimWorldState"), load("/Game/Core/MPC_SJMotion")
        lib = ue.MaterialLibrary
        base = dict(SeasonIndex=0, Wetness=0, SnowCover=0, FrostLevel=0, RainIntensity=0, PuddleFill=0, DeciduousBareness=0, UrbanLightWeight=0,
                    WindStrength=.25, WindTime=2)
        for k, v in {**base, **s["mpc"]}.items():
            lib.set_scalar_parameter_value(self.world, world, k, float(v))
        lib.set_vector_parameter_value(self.world, world, "SeasonalFoliageTint", ue.LinearColor(*s.get("tint", (.95, 1.01, .86)), 1))
        rise = dict(dry=.68, rain=.55, night=-.5, snow=.5)[name]
        lib.set_vector_parameter_value(self.world, world, "SunDirection", ue.LinearColor(.45, .58, rise, 0))
        lib.set_scalar_parameter_value(self.world, world, "CloudCoverage", 1.0 if s.get("cloud") else .15)
        lib.set_vector_parameter_value(self.world, motion, "Gust012", ue.LinearColor(.4, .3, .2, 0))
        lib.set_scalar_parameter_value(self.world, motion, "PhaseSec", 7.3)
        self.sky.recapture_sky()

    def shoot(self, name, eye, target, fov=52.0):
        loc = ue.Vector(*eye)
        rot = ue.MathLibrary.find_look_at_rotation(loc, ue.Vector(*target))
        self.cam.set_actor_location_and_rotation(loc, rot, False, False)
        ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(loc, rot)
        self.cap.set_editor_property("fov_angle", fov)
        for _ in range(36):
            self.cap.capture_scene()
            yield
        ue.RenderingLibrary.export_render_target(self.world, self.rt, str(self.out), name + ".png")
        ue.log(f"[SJS] shot {name}")


def views():
    """Mesh frame: Unreal y is minus the Blender y, so the yard corner faces +y."""
    v = {
        "wall": ((-260, 560, 160), (-60, 0, 130), 60), "bay": ((60, 470, 155), (330, 40, 190), 62), "paving": ((-150, 640, 150), (60, 250, -10), 55),
        "cloth": ((270, 260, 170), (205, 42, 180), 58), "lamps": ((330, 330, 215), (320, 95, 240), 62),
        "plaster": ((-300, 210, 160), (-330, 0, 150), 60), "tile": ((560, 560, 330), (330, 90, 345), 45), "shore": ((-120, 1620, 120), (-160, 900, -60), 62),
    }
    v = {k: ((e[0], e[1], e[2] + LIFT), (t[0], t[1], t[2] + LIFT), f) for k, (e, t, f) in v.items()}
    for i in range(0, len(KIT), 6):
        x = (i // 6) * 6000
        v[f"kit{i // 6 + 1}"] = ((x + 425, 10000 + 760, 300 + 215), (x + 425, 10000, 300 + 78), 68)
    for i in range(0, len(LEAVES), 2):
        x = (i // 2) * 6000
        v[f"leaf{i // 2 + 1}"] = ((x + 140, 20000 + 430, 300 + 165), (x + 140, 20000, 300 + 140), 66)
        v[f"leafback{i // 2 + 1}"] = ((x + 140, 20000 - 430, 300 + 100), (x + 140, 20000, 300 + 150), 66)
    v["roof"] = ((330, 900, 520 + LIFT), (330, 60, 400 + LIFT), 40)
    v["wall2"] = ((30000 - 260, 1300 + 560, 160 + LIFT), (30000 - 60, 1300, 130 + LIFT), 60)
    v["wall3"] = ((126000 - 260, 1300 + 560, 160 + LIFT), (126000 - 60, 1300, 130 + LIFT), 60)
    v["blend"] = ((-60000, 560, 300 + 160), (-60000, -200, 300), 62)
    v["water"] = ((-900, 1900, 170), (-900, -4000, -500), 70)
    return v


def cost(s, ground):
    """GPU time per 1080p capture of ground filling the frame, against the engine's plain material. Logged, not judged."""
    import time
    rt = ue.RenderingLibrary.create_render_target2d(s.world, 1920, 1080, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    s.cap.set_editor_property("texture_target", rt)
    comp = s.put(ground, (90000, 90000, 300))
    s.cam.set_actor_location_and_rotation(ue.Vector(90000, 190000, 650), ue.Rotator(pitch=-89, yaw=0), False, False)
    base = {}
    for name in ("plain", "Stone_Paver", "Stone_Ashlar", "Plaster_Lime"):
        comp.set_material(0, load("/Engine/BasicShapes/BasicShapeMaterial" if name == "plain" else f"{MAT}/MI_{name}"))
        for _ in range(60):
            s.cap.capture_scene()
            yield
        runs = []
        for _ in range(12):
            t = time.perf_counter()
            for _ in range(12):
                s.cap.capture_scene()
            ue.RenderingLibrary.read_render_target_pixel(s.world, rt, 4, 4)      # waits for the GPU
            runs.append((time.perf_counter() - t) * 1000 / 12)
            yield
        base[name] = sorted(runs)[len(runs) // 2]
        ue.log(f"[SJS] cost {name}: {base[name]:.2f} ms, {base[name] - base['plain']:+.2f} over plain")
    comp.get_owner().destroy_actor()
    s.cap.set_editor_property("texture_target", s.rt)


def frames():
    OUT.mkdir(parents=True, exist_ok=True)
    low = os.environ.get("SJS_QUALITY", "") == "low"
    s = Stage()
    corner, kit, cards, ground = mesh("SM_SwCorner"), mesh("SM_SwKit"), mesh("SM_SwCards"), mesh("SM_SwGround")
    blend = mesh("SM_SwBlend")
    plane = load("/Engine/BasicShapes/Plane")
    s.put(corner, (0, 0, LIFT))
    s.put(corner, (30000, 1300, LIFT))                             # a second building, to see another history
    s.put(corner, (126000, 1300, LIFT))                            # an origin that lands in the neglected minority
    s.put(blend, (-60000, 0, 300), mat="Ground_Blend")
    s.put(plane, (0, 0, 0), scale=(3000, 3000, 1), mat="Water")
    s.put(ground, (0, 0, -330), scale=(12, 12, 1), mat="Mud_Tidal")
    for i, slot in enumerate(KIT):                                 # above the tide marks, on their own ground
        page, j = divmod(i, 6)
        s.put(kit, (page * 6000 + j * 170, 10000, 300), mat=slot)
    for page in range((len(KIT) + 5) // 6):
        s.put(ground, (page * 6000 + 425, 10000, 300), mat="Stone_Paver")
    for i, slot in enumerate(LEAVES):
        page, j = divmod(i, 2)
        s.put(cards, (page * 6000 + j * 280, 20000, 300), mat=slot)
        if j == 0:
            s.put(ground, (page * 6000 + 140, 20000, 300), mat="Turf")
    s.lamp((195, 95, 243 + LIFT), 12, 2100, 700, False)
    s.lamp((445, 95, 243 + LIFT), 16, 2300, 700, False)
    s.lamp((320, -90, 170 + LIFT), 60, 2600, 900)
    hold_textures()
    ue.SystemLibrary.execute_console_command(s.world, "Editor.AsyncAssetCompilationFinishAll")
    for _ in range(240):
        s.cap.capture_scene()
        yield
    if low:
        for group in ("ViewDistance", "AntiAliasing", "Shadow", "GlobalIllumination", "Reflection", "PostProcess", "Texture", "Effects",
                      "Foliage", "Shading"):
            ue.SystemLibrary.execute_console_command(s.world, f"sg.{group}Quality 0")
        yield from cost(s, ground)
    pick = [x for x in os.environ.get("SJS_VIEWS", "").split(",") if x]
    states = [x for x in os.environ.get("SJS_STATES", "").split(",") if x] or list(STATES)
    for state in states:
        s.state(state)
        yield from s.settle()
        for name, (eye, target, fov) in views().items():
            if not pick or name in pick:
                yield from s.shoot(f"{name}-{state}" + ("-low" if low else ""), away(eye), away(target), fov)
    EAL.delete_directory(TMP)


def main():
    """Returns the frame generator. session.py advances it once per editor tick."""
    return frames()
