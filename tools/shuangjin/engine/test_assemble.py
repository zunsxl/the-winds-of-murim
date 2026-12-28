"""Unit tests for Wave-2 Title visibility, conservative occlusion, and Detail sublevel routing in assemble.py."""
from __future__ import annotations

import importlib
import math
import sys
import unittest
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
