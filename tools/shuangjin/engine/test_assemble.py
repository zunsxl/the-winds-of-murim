"""Unit tests for Wave-2 Title visibility, conservative occlusion, and Detail sublevel routing in assemble.py."""
from __future__ import annotations

import importlib
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


def load_assemble():
    engine_dir = Path(__file__).resolve().parent
    repo_root = engine_dir.parents[2]
    fake_ue = MagicMock()
    fake_util = MagicMock()
    fake_util.ROOT = repo_root
    fake_util.MAP = "/Game/Maps/L_ShuangjinCrossings"
    fake_util.DETAIL_MAP = "/Game/Maps/L_ShuangjinCrossings_Detail"
    fake_util.MESHES = "/Game/Shuangjin/Meshes"
    fake_util.MATERIALS = "/Game/Shuangjin/Materials"
    fake_util.exists.return_value = True
    with patch.dict(sys.modules, {"unreal": fake_ue, "ue_util": fake_util}), patch.object(
            sys, "path", [str(engine_dir), str(repo_root), *sys.path]):
        sys.modules.pop("assemble", None)
        mod = importlib.import_module("assemble")
    return mod, fake_ue, fake_util


class AssembleWave2Tests(unittest.TestCase):
    def setUp(self):
        self.mod, self.ue, self.util = load_assemble()
        self.seg = ((-25500.0, 4700.0, 650.0), (-23300.0, 8100.0, 900.0))
        self.target = (-7500.0, 4300.0, 1300.0)

    def test_groundcover_cull_cap_and_fair_weather_and_interiors_defer(self):
        mod = self.mod
        small = {"min": [-0.5, -0.5, 0.0], "max": [0.5, 0.5, 1.0], "nanite": True, "slots": ["Leaf_A"]}
        # SM_Grass_Patch with cull=0 in JSON uses GROUNDCOVER_CULL_CAP (7500 cm) -> defers far away.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Plants", "mesh": "SM_Grass_Patch_01", "cull": 0, "at": [5000.0, 0.0, 0.0]}, small, self.seg))
        self.assertFalse(mod.is_detail_placement(
            {"group": "Plants", "mesh": "SM_Grass_Patch_01", "cull": 0, "at": [-23000.0, 7000.0, 700.0]},
            small, self.seg))
        # Fair-weather props are no longer exempted once TimeWeather binds streamed sublevels.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Trade", "mesh": "SM_Basket", "fair": True, "at": [5000.0, 0.0, 0.0]}, small, self.seg))
        # Landmark interiors/fixtures and indoor rugs/ladders always defer; landmark shells stay persistent.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Landmarks", "mesh": "SM_GrandTeahouse_Interior", "at": [-15000.0, 4000.0, 500.0]},
            small, self.seg))
        self.assertTrue(mod.is_detail_placement(
            {"group": "Landmarks", "mesh": "SM_GrandTeahouse_Fixtures", "at": [-15000.0, 4000.0, 500.0]},
            small, self.seg))
        self.assertFalse(mod.is_detail_placement(
            {"group": "Landmarks", "mesh": "SM_GrandTeahouse_Shell", "at": [-15000.0, 4000.0, 500.0]},
            small, self.seg))
        self.assertTrue(mod.is_detail_placement(
            {"group": "Furniture", "mesh": "SM_Rug_Indigo", "cull": 0, "at": [-23000.0, 7000.0, 700.0]},
            small, self.seg))
        self.assertTrue(mod.is_detail_placement(
            {"group": "Street", "mesh": "SM_Ladder_Short", "cull": 0, "at": [-23000.0, 7000.0, 700.0]},
            small, self.seg))
        # Pass-3: strictly GPU-culled props (> cull + 200 cm) defer cleanly; props inside cull distance stay Persistent.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Plants", "mesh": "SM_Grass_Turf_A", "cull": 5500, "at": [-17000.0, 7000.0, 700.0]},
            small, self.seg))
        self.assertFalse(mod.is_detail_placement(
            {"group": "Plants", "mesh": "SM_Grass_Turf_A", "cull": 5500, "at": [-20000.0, 7000.0, 700.0]},
            small, self.seg))
        # Pass-3: indoor rooms_* props always defer, while exterior sheltered dressing_* banners stay Persistent.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Furniture", "mesh": "SM_Bed_Plank", "table": "rooms_dressing_D1", "cull": 0,
             "at": [-23000.0, 7000.0, 700.0]}, small, self.seg))
        self.assertTrue(mod.is_detail_placement(
            {"group": "Trade", "mesh": "SM_Net_Hung", "table": "rooms_dressing_D2", "cull": 0,
             "at": [-23000.0, 7000.0, 700.0]}, small, self.seg))
        self.assertFalse(mod.is_detail_placement(
            {"group": "Street", "mesh": "SM_Banner_Pole_Ochre", "table": "dressing_D4", "dry": True, "cull": 0,
             "at": [-20000.0, 7000.0, 700.0]}, small, self.seg))

    def test_frustum_cull_and_morning_shadow_retention(self):
        mod = self.mod
        cams = mod.title_cameras(self.seg, self.target, samples=5)
        # Behind camera (-X far west): strictly outside frustum and shadow travels further west (-X).
        self.assertFalse(mod.in_title_frustum((-60000.0, 4000.0, 0.0), (-58000.0, 6000.0, 2000.0), cams))
        # Directly ahead of camera: inside frustum.
        self.assertTrue(mod.in_title_frustum((-10000.0, 4000.0, 0.0), (-9000.0, 5000.0, 1200.0), cams))
        # Derived from supported desktop aspect bounds [1.55, 2.45] (21:9 ultrawide + 16:10) with margin.
        base_hfov_rad = math.radians(mod.TITLE_CAMERA_BASE_FOV_DEG)
        base_vfov_rad = 2.0 * math.atan(math.tan(0.5 * base_hfov_rad) / (16.0 / 9.0))
        required_21x9_hfov_deg = math.degrees(2.0 * math.atan(math.tan(0.5 * base_vfov_rad) * mod.MAX_SUPPORTED_ASPECT))
        required_16x10_vfov_deg = math.degrees(2.0 * math.atan(math.tan(0.5 * base_hfov_rad) / mod.MIN_SUPPORTED_ASPECT))
        self.assertGreater(mod.TITLE_FRUSTUM_HFOV_DEG, required_21x9_hfov_deg)
        self.assertGreater(mod.TITLE_FRUSTUM_VFOV_DEG, required_16x10_vfov_deg)
        self.assertGreaterEqual(mod.OCCLUDER_GRID_W, 590)
        self.assertEqual(mod.TITLE_FRUSTUM_MARGIN_CM, 300.0)
        self.assertEqual(mod.DETAIL_CULL_MARGIN_CM, 200.0)
        # Ultrawide 21:9 edge placement (~44 deg off-axis from Title camera): strictly inside 96-deg frustum.
        self.assertTrue(mod.in_title_frustum((-15500.0, 14300.0, 400.0), (-15300.0, 14500.0, 700.0), cams, cast_shadow=False))
        # Tall tower strictly outside right (+Y, south) edge of 96-deg frustum casts a 09:00 AM shadow toward (-X, -Y) into view.
        lo, hi = (-15000.0, 45000.0, 0.0), (-14000.0, 46000.0, 22000.0)
        self.assertFalse(mod.in_title_frustum(lo, hi, cams, cast_shadow=False))
        self.assertTrue(mod.in_title_frustum(lo, hi, cams, cast_shadow=True))

    def test_conservative_occluder_and_protected_groups(self):
        mod = self.mod
        # Huge solid wall directly in front of camera at X=-15000 cm, spanning Y=[-10000, 20000], Z=[0, 5000].
        stock = {
            "SM_BigWall": {"group": "Walls", "min": [-2.0, -150.0, 0.0], "max": [2.0, 150.0, 50.0], "slots": []},
            "SM_HiddenHouse": {"group": "Houses", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 8.0], "slots": []},
            "SM_TallPeak": {"group": "Houses", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 130.0], "slots": []},
            "SM_Quay": {"group": "Quays", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 4.0], "slots": []},
            "SM_Bridge": {"group": "Bridges", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 4.0], "slots": []},
            "SM_Vista": {"group": "Vista", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 8.0], "slots": []},
        }
        wall_row = {"group": "Walls", "mesh": "SM_BigWall", "at": [-15000.0, 5000.0, 0.0], "yaw": 0.0}
        view = mod.build_title_visibility([wall_row], stock, segment=self.seg, target=self.target, fbx_root=Path("/nonexistent"))
        hidden = {"group": "Houses", "mesh": "SM_HiddenHouse", "at": [-5000.0, 5000.0, 500.0], "yaw": 0.0}
        tall = {"group": "Houses", "mesh": "SM_TallPeak", "at": [-5000.0, 5000.0, 500.0], "yaw": 0.0}
        self.assertTrue(mod.is_detail_placement(hidden, stock["SM_HiddenHouse"], self.seg, view))
        self.assertFalse(mod.is_detail_placement(tall, stock["SM_TallPeak"], self.seg, view))
        # Pass-3: Quays occluded behind waterfront geometry now defer, while visible waterfront Quays stay Persistent.
        self.assertTrue(mod.is_detail_placement(
            {"group": "Quays", "mesh": "SM_Quay", "at": [-5000.0, 5000.0, 500.0], "yaw": 0.0},
            stock["SM_Quay"], self.seg, view))
        self.assertFalse(mod.is_detail_placement(
            {"group": "Quays", "mesh": "SM_Quay", "at": [-18000.0, 5000.0, 500.0], "yaw": 0.0},
            stock["SM_Quay"], self.seg, view))
        # Protected groups (Bridges, Vista in front of camera) are NEVER occluded.
        for grp, mesh in (("Bridges", "SM_Bridge"), ("Vista", "SM_Vista")):
            row = {"group": grp, "mesh": mesh, "at": [-5000.0, 5000.0, 500.0], "yaw": 0.0}
            self.assertFalse(mod.is_detail_placement(row, stock[mesh], self.seg, view))
        # Offscreen tall shadow caster whose 09:00 AM shadow enters the Title view must NOT be falsely screen-occluded.
        shadow_wall_info = {"group": "Walls", "min": [-2.0, -2.0, 0.0], "max": [2.0, 2.0, 220.0], "slots": []}
        shadow_wall = {"group": "Walls", "mesh": "SM_TallShadowWall", "at": [-14500.0, 45500.0, 0.0], "yaw": 0.0}
        self.assertFalse(mod._in_title_frustum_direct(*mod._world_aabb(shadow_wall, shadow_wall_info), view.cams))
        self.assertTrue(mod._shadow_in_title_frustum(*mod._world_aabb(shadow_wall, shadow_wall_info), view.cams))
        self.assertFalse(mod.is_detail_placement(shadow_wall, shadow_wall_info, self.seg, view))
        # Non-zero pitch/roll placements fall back safely to conservative AABB occlusion rather than yaw-only FBX transforms.
        tilted_hidden = {"group": "Houses", "mesh": "SM_HiddenHouse", "at": [-5000.0, 5000.0, 500.0],
                         "yaw": 0.0, "pitch": 15.0, "roll": 5.0}
        self.assertTrue(mod.is_detail_placement(tilted_hidden, stock["SM_HiddenHouse"], self.seg, view))

    def test_door_classification_frustum_backfacing_and_occlusion(self):
        mod = self.mod
        stock = {"SM_BigWall": {"group": "Walls", "min": [-2.0, -150.0, 0.0], "max": [2.0, 150.0, 50.0], "slots": []}}
        wall_row = {"group": "Walls", "mesh": "SM_BigWall", "at": [-10000.0, 5000.0, 0.0], "yaw": 0.0}
        view = mod.build_title_visibility([wall_row], stock, segment=self.seg, target=self.target, fbx_root=Path("/nonexistent"))
        # Waterfront door facing west (yaw=180 -> +Y outward normal = (-1, 0) toward Title camera): Persistent.
        self.assertFalse(view.is_door_detail({"id": "D_Front", "at": [-15000.0, 5000.0, 300.0], "yaw": 180.0, "width": 180.0}))
        # Back-facing door (yaw=0 -> outward normal (+1, 0) away from Title camera): Detail.
        self.assertTrue(view.is_door_detail({"id": "D_Back", "at": [-15000.0, 5000.0, 300.0], "yaw": 0.0, "width": 180.0}))
        # Behind camera (outside frustum): Detail.
        self.assertTrue(view.is_door_detail({"id": "D_Behind", "at": [-50000.0, 5000.0, 300.0], "yaw": 0.0, "width": 180.0}))
        # Front-facing door occluded behind solid wall: Detail.
        self.assertTrue(view.is_door_detail({"id": "D_Occluded", "at": [-4000.0, 5000.0, 500.0], "yaw": 180.0, "width": 180.0}))

    def test_window_spill_and_diffuse_return_are_independent_of_room_lamps_and_low_fills(self):
        lamp = dict(kind="Room", owner="D2-01", at=[50, 0, 435], radius=640, kelvin=2950, lumens=450, shadow=True)
        direct = dict(kind="Window", at=[0, 0, 230], cone=[17, -46, 36], radius=255, kelvin=8200, lumens=6)
        bounce = dict(kind="Window", at=[150, 0, 195], cone=[10, -23, 78], radius=210, kelvin=8200, diffuse=.25)
        fill = dict(lamp, kind="Fill", shadow=False)
        actors = [MagicMock() for _ in range(4)]
        self.ue.Rotator.side_effect = SimpleNamespace
        self.util.props.side_effect = lambda obj, **fields: vars(obj).update(fields)
        with patch.object(self.mod, "spawn", side_effect=actors) as spawn:
            self.mod.lights([lamp, direct, bounce, fill])
        self.assertEqual([call.args[0] for call in spawn.call_args_list],
                         [self.ue.PointLight, self.ue.SpotLight, self.ue.SpotLight, self.ue.PointLight])
        self.assertEqual([call.args[-1] for call in spawn.call_args_list],
                         [("MurimUrbanLight",), ("MurimWindowLight",), ("MurimWindowLight",),
                          ("MurimLowTierInteriorFill",)])
        for actor, row in zip(actors[1:3], (direct, bounce)):
            yaw, pitch, outer = row["cone"]
            actor.set_actor_rotation.assert_called_once_with(SimpleNamespace(yaw=yaw, pitch=pitch), False)
            comp = actor.light_component
            inner = outer / 2 if "diffuse" in row else outer / 4
            self.assertEqual((comp.inner_cone_angle, comp.outer_cone_angle), (inner, outer))
            self.assertEqual((comp.attenuation_radius, comp.temperature), (row["radius"], row["kelvin"]))
            self.assertEqual(comp.volumetric_scattering_intensity, 0)
            comp.set_cast_shadows.assert_called_once_with(False)
            comp.set_visibility.assert_called_once_with(False)
        room, sky, reflected, low = [actor.light_component for actor in actors]
        room.set_cast_shadows.assert_called_once_with(True)
        room.set_intensity.assert_called_once_with(450 * .24)
        low.set_intensity.assert_called_once_with(450)
        self.assertEqual(sky.intensity_units, self.ue.LightUnits.LUMENS)
        sky.set_intensity.assert_called_once_with(6 * .24)
        self.assertEqual(reflected.intensity_units, self.ue.LightUnits.UNITLESS)
        self.assertFalse(reflected.use_inverse_squared_falloff)
        self.assertEqual(reflected.specular_scale, 0)
        reflected.set_intensity.assert_called_once_with(.25)

    def test_relighting_twice_replaces_only_dedicated_detail_fixtures_and_lights(self):
        fixture = dict(table="rooms_lanterns", group="Street", mesh="SM_Lantern_Bracket",
                       at=[100, 100, 490], dry=True, solid=False, shadow=False)
        dressing = dict(fixture, table="rooms_dressing_D2", at=[200, 100, 490])
        stock = {fixture["mesh"]: dict(min=[0, 0, 0], max=[.5, .5, 1], collision="none", nanite=False)}
        window = dict(kind="Window", at=[0, 0, 230], cone=[17, -46, 36], radius=255, kelvin=8200, lumens=6)
        data = dict(mesh=[fixture, dressing], lights=[window])
        tables = MagicMock()
        tables.read.return_value = data, []
        tables.manifest_rows.return_value = stock
        with patch.dict(sys.modules, {"unreal": self.ue, "ue_util": self.util, "assemble": self.mod, "tables": tables}):
            sys.modules.pop("tools.shuangjin.engine.relight", None)
            relight = importlib.import_module("tools.shuangjin.engine.relight")

        editor = self.ue.get_editor_subsystem.return_value
        library = self.ue.MurimCityAssemblyLibrary
        live = []
        level = None

        def activate(name):
            nonlocal level
            level = name
            return True

        def add(folder):
            self.assertEqual(level, "L_ShuangjinCrossings_Detail")
            actor = MagicMock()
            actor.get_folder_path.return_value = folder
            live.append(actor)
            return actor

        def remove(old):
            for actor in old:
                live.remove(actor)
            return True

        editor.set_current_level_by_name.side_effect = activate
        library.set_current_level_to_persistent.side_effect = lambda world: activate("Persistent")
        library.spawn_instance_container.side_effect = lambda world, label, folder, entries: add(folder)
        editor.get_all_level_actors.return_value = live
        editor.destroy_actors.side_effect = remove
        self.mod.spawn = lambda cls, label, at, yaw, folder, tags: add(folder)
        self.mod.paper_lets_light_through = MagicMock()
        self.assertFalse(self.mod.meshes(data["mesh"], stock, None))
        self.mod.lights(data["lights"])
        folders = ["City/Street", "Lights/Street", "Lights/Window"]
        self.assertCountEqual([a.get_folder_path() for a in live], folders)
        ordinary, = [a for a in live if a.get_folder_path() == "City/Street"]
        for _ in range(2):
            previous = set(live)
            relight.main()
            self.assertEqual(previous.intersection(live), {ordinary})
            self.assertCountEqual([a.get_folder_path() for a in live], folders)
            self.assertEqual(level, "Persistent")
        self.assertEqual(library.save_streaming_sublevels.call_count, 2)
        self.assertEqual(editor.save_current_level.call_count, 2)

        tables.read.return_value = data, ["invalid inward light cone"]
        with self.assertRaisesRegex(RuntimeError, "table faults"):
            relight.main()
        self.assertEqual(editor.destroy_actors.call_count, 2)

        tables.read.return_value = data, []
        editor.destroy_actors.side_effect = lambda old: False
        with self.assertRaisesRegex(RuntimeError, "previous lighting actors"):
            relight.main()
        editor.destroy_actors.side_effect = remove
        self.util.exists.return_value = False
        with self.assertRaisesRegex(RuntimeError, "lantern fixtures"):
            relight.main()
        self.assertEqual(library.save_streaming_sublevels.call_count, 2)
        self.assertEqual(editor.save_current_level.call_count, 2)

    def test_sublevel_routing_restores_persistent_for_lights_shelter_weather_effects(self):
        mod = self.mod
        level_sub = MagicMock()
        level_sub.set_current_level_by_name.side_effect = [False, True, True, True]
        actor_sub = MagicMock()
        actor_sub.spawn_actor_from_class.side_effect = lambda *a, **k: MagicMock()
        actor_sub.get_all_level_actors.return_value = []
        world_sub = MagicMock()
        self.ue.get_editor_subsystem.side_effect = lambda cls: (
            level_sub if cls == self.ue.LevelEditorSubsystem else
            actor_sub if cls == self.ue.EditorActorSubsystem else world_sub
        )
        self.ue.MurimCityAssemblyLibrary.create_streaming_sublevel.return_value = True

        # 1. Lights spawn in Detail and restore Persistent.
        mod.lights([{"kind": "Room", "owner": "D1-01", "at": [0, 0, 100], "radius": 500, "kelvin": 3000, "lumens": 200}])
        self.ue.MurimCityAssemblyLibrary.create_streaming_sublevel.assert_called_once()
        self.assertEqual(self.ue.MurimCityAssemblyLibrary.set_current_level_to_persistent.call_count, 1)

        # 2. Weather spawns in Detail reusing existing sublevel and restores Persistent.
        mod.weather({})
        self.assertEqual(self.ue.MurimCityAssemblyLibrary.set_current_level_to_persistent.call_count, 2)

        # 3. Effects spawn in Detail and restore Persistent.
        with patch.object(mod.particles, "effect_cells", return_value={}):
            mod.effects([{"kind": "Hearth", "at": [0, 0, 100]}], {})
        self.assertEqual(self.ue.MurimCityAssemblyLibrary.set_current_level_to_persistent.call_count, 3)

        # 4. Shelter volumes spawn in Detail while fallback actor stays outside Detail (in Persistent).
        lot = {"id": "D1-01", "centerCm": [0, 0, 0], "footprintCm": [[0, 0], [0, 0], [500, 400]], "storeys": 2, "yawDeg": 0}
        mod.shelter([], [lot])
        self.assertEqual(self.ue.MurimCityAssemblyLibrary.set_current_level_to_persistent.call_count, 4)

        # 5. Exception inside _in_detail_sublevel still restores Persistent.
        level_sub.set_current_level_by_name.side_effect = [True]
        with self.assertRaises(RuntimeError):
            with mod._in_detail_sublevel():
                raise RuntimeError("boom")
        self.assertEqual(self.ue.MurimCityAssemblyLibrary.set_current_level_to_persistent.call_count, 5)

    def test_groundcover_cull_caps_fade_shadows_wpo_and_vfx_bounds(self):
        mod = self.mod
        # Groundcover cull caps include Turf (5000), Mid (4500), Short (3500) with smooth 800 cm fade-out.
        for mesh, authored, expected in (
            ("SM_Grass_Turf_A", 5500, 5000),
            ("SM_Grass_Mid_B", 7000, 4500),
            ("SM_Grass_Short_A", 7000, 3500),
            ("SM_Grass_Patch_B", 11000, 7500),
        ):
            self.assertEqual(mod.mesh_cull_cm({"group": "Plants", "mesh": mesh, "cull": authored}), expected)
            self.assertEqual(mod.start_cull_cm(mesh, expected), expected - 800)
        self.assertEqual(mod.start_cull_cm("SM_House_01", 9000), 0)

        # Tiny groundcover and distant hillside SM_Forest_* (> 60 m outside city footprint) drop shadows;
        # near SM_Forest_* and hero SM_Tree_* keep shadows.
        for mesh in ("SM_Grass_Tall_B", "SM_Fern_C", "SM_Reed_A", "SM_Rush_B"):
            self.assertFalse(mod.batch_casts_shadow({"group": "Plants", "mesh": mesh, "at": [0, 0, 0], "shadow": True}))
        self.assertTrue(mod.batch_casts_shadow({"group": "Trade", "mesh": "SM_Reed_Bundle", "at": [0, 0, 0], "shadow": True}))
        self.assertTrue(mod.batch_casts_shadow({"group": "Plants", "mesh": "SM_Forest_A", "at": [21000, 0, 500], "shadow": True}))
        self.assertFalse(mod.batch_casts_shadow({"group": "Plants", "mesh": "SM_Forest_A", "at": [28000, 0, 1500], "shadow": True}))
        self.assertTrue(mod.batch_casts_shadow({"group": "Plants", "mesh": "SM_Tree_Camphor_A", "at": [28000, 0, 500], "shadow": True}))

        # Tightened WPO distances: grass 2200, shrubs 3000, forest 4500, hero trees 6500, flat ivy 0.
        tall_leaf = {"slots": ["Bark", "Leaf_Broad"], "min": [0, 0, 0], "max": [4, 4, 10]}
        tall_shrub = {"slots": ["Bark", "Leaf_Broad"], "min": [0, 0, 0], "max": [3, 3, 3.1]}
        grass = {"slots": ["Grass_Blade"], "min": [0, 0, 0], "max": [2, 2, 0.7]}
        self.assertEqual(mod.wind_distance(grass, group="Plants", name="SM_Grass_Patch_B"), 2200)
        self.assertEqual(mod.wind_distance(tall_shrub, group="Plants", name="SM_Shrub_D"), 3000)
        self.assertEqual(mod.wind_distance(tall_leaf, group="Plants", name="SM_Forest_A"), 4500)
        self.assertEqual(mod.wind_distance(tall_leaf, group="Plants", name="SM_Tree_Camphor_A"), 6500)
        self.assertEqual(mod.wind_distance(tall_leaf, group="Plants", name="SM_Ivy_D1_01"), 0)

        # Persistent FixedBounds in MurimVfxBuilderLibrary.cpp must strictly enclose every placed SJ_* batch + travel pad.
        import re
        vfx_cpp = (Path(__file__).resolve().parents[3] / "Source/MurimEditor/Private/MurimVfxBuilderLibrary.cpp").read_text(encoding="utf-8")
        cpp_bounds = {
            m.group(1): (float(m.group(2)), float(m.group(3)), float(m.group(4)))
            for m in re.finditer(r'TEXT\("SJ_(\w+)"\),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+)', vfx_cpp)
        }
        from tools.shuangjin.engine import tables
        tbl, probs = tables.read()
        self.assertEqual(probs, [])
        batches = mod.particles.effect_cells(tbl["effects"], 2 * mod.SECTOR_CM)
        checked_batches = 0
        for (kind, cell), sites in batches.items():
            self.assertIn(kind, cpp_bounds, f"Missing persistent bounds for SJ_{kind}")
            pad = mod.EFFECT_BOUNDS_PAD_CM.get(kind, (300.0, 300.0, 400.0))
            bx, by, bz = cpp_bounds[kind]
            for start in range(0, len(sites), mod.MAX_EFFECT_SITES):
                part = sites[start:start + mod.MAX_EFFECT_SITES]
                half = [r.get("extent", (30, 30, 30)) for r in part]
                lo = [min(r["at"][i] - h[i] for r, h in zip(part, half)) for i in range(3)]
                hi = [max(r["at"][i] + h[i] for r, h in zip(part, half)) for i in range(3)]
                need = [(b - a) * 0.5 + p for a, b, p in zip(lo, hi, pad)]
                self.assertLessEqual(need[0], bx, f"SJ_{kind} cell {cell} X {need[0]:.1f} > {bx}")
                self.assertLessEqual(need[1], by, f"SJ_{kind} cell {cell} Y {need[1]:.1f} > {by}")
                self.assertLessEqual(need[2], bz, f"SJ_{kind} cell {cell} Z {need[2]:.1f} > {bz}")
                checked_batches += 1
        self.assertGreater(checked_batches, 20)

    def test_point_light_gi_reflection_draw_distance_and_volumetric_rules(self):
        mod = self.mod
        spawned = []

        def make_actor(*args, **kwargs):
            actor = MagicMock()
            spawned.append(actor)
            return actor

        actor_sub = MagicMock()
        actor_sub.spawn_actor_from_class.side_effect = make_actor
        self.ue.get_editor_subsystem.return_value = actor_sub
        captured = []
        self.util.props.side_effect = lambda obj, **kw: captured.append(kw)

        cases = [
            ({"kind": "Hearth", "owner": "D1-01", "at": [0, 0, 100], "radius": 340, "kelvin": 2650, "lumens": 200}, False, False),
            ({"kind": "Fill", "owner": "D1-01", "at": [0, 0, 100], "radius": 600, "kelvin": 3200, "lumens": 180}, True, False),
            ({"kind": "Room", "owner": "D1-01", "at": [0, 0, 100], "radius": 600, "kelvin": 2900, "lumens": 230}, False, False),
            ({"kind": "Room", "owner": "D4-02", "at": [8940, -980, 1300], "radius": 640, "kelvin": 2850, "lumens": 260}, False, True),
            ({"kind": "Threshold", "owner": "D1-01", "at": [0, 0, 300], "radius": 640, "kelvin": 2850, "lumens": 560}, False, False),
            ({"kind": "Threshold", "owner": "D1-02", "at": [500, 0, 300], "radius": 640, "kelvin": 2850, "lumens": 760}, False, True),
        ]
        for idx, (row, fill, shadow) in enumerate(cases):
            mod._spawn_point_light(idx, row, fill, shadow)

        # Hearth & Fill: no GI; Fill & unshadowed Room: no reflection; shadowed Room keeps reflection; Room draw=4000/fade=1500.
        self.assertEqual(captured[0]["indirect_lighting_intensity"], 0.0)
        spawned[0].light_component.set_affect_global_illumination.assert_called_once_with(False)
        spawned[0].light_component.set_affect_reflection.assert_called_once_with(True)
        self.assertEqual(captured[1]["indirect_lighting_intensity"], 0.0)
        spawned[1].light_component.set_affect_global_illumination.assert_called_once_with(False)
        spawned[1].light_component.set_affect_reflection.assert_called_once_with(False)
        self.assertEqual((captured[2]["max_draw_distance"], captured[2]["max_distance_fade_range"]), (4000.0, 1500.0))
        self.assertEqual(captured[2]["indirect_lighting_intensity"], 1.0)
        spawned[2].light_component.set_affect_reflection.assert_called_once_with(False)
        spawned[3].light_component.set_affect_reflection.assert_called_once_with(True)
        # Volumetric scattering restricted to shadowed Threshold/Street/Beacon lights only.
        self.assertEqual(captured[4]["volumetric_scattering_intensity"], 0.0)
        self.assertEqual(captured[5]["volumetric_scattering_intensity"], 0.25)


if __name__ == "__main__":
    unittest.main()
