"""Exercise the importer's selection and ledger without starting an editor."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


def load_importer():
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("import_assets", here / "import_assets.py")
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(
            sys, "path", [str(here), str(here.parents[2]), *sys.path]):
        spec.loader.exec_module(module)
    return module


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.importer = load_importer()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stage = self.importer.STAGE = Path(temp.name)
        self.importer.LEDGER = self.stage / "imported.json"
        (self.stage / "Manifest").mkdir()
        self.bridges = self.manifest("Bridges", "SM_Deck", "SM_Arch")
        self.manifest("Houses", "SM_House")
        self.manifest("Proof", "SM_AxisProof")
        env = patch.dict(os.environ, {"SJX_GROUPS": "", "SJX_NAMES": "", "SJX_FORCE": "", "SJX_RECONFIGURE": ""})
        env.start()
        self.addCleanup(env.stop)

    def manifest(self, group, *names):
        folder = self.stage / "Meshes" / group
        folder.mkdir(parents=True, exist_ok=True)
        rows = []
        for name in names:
            source = folder / f"{name}.fbx"
            source.write_bytes(b"GlobalSettings fixture")
            rows.append({"group": group, "name": name, "file": source.relative_to(self.stage).as_posix(),
                         "slots": [], "triangles": 12, "collision": "none", "nanite": False,
                         "min": [0, 0, 0], "max": [1, 1, 1]})
        (self.stage / "Manifest" / f"{group}.json").write_text(json.dumps({"meshes": rows}), encoding="utf-8")
        return rows

    def test_default_and_explicit_proof(self):
        self.assertEqual([row["name"] for row in self.importer.rows()], ["SM_Deck", "SM_Arch", "SM_House"])
        self.assertEqual([row["name"] for row in self.importer.rows(groups=("Proof",))], ["SM_AxisProof"])

    def test_bad_requests_stop_before_editor_changes(self):
        for groups, names, error in [("Bridges", "SM_Deck,SM_House", "SM_House"),
                                     ("Bridges,Typo", "", "Typo"), ("", ",", "empty item"),
                                     ("", "SM_Deck,SM_Arc", "SM_Arc"), ("", "SM_AxisProof", "SM_AxisProof")]:
            with self.subTest(groups=groups, names=names), self.assertRaisesRegex(RuntimeError, error):
                os.environ.update(SJX_GROUPS=groups, SJX_NAMES=names)
                self.importer.main()
        self.importer.ue.SystemLibrary.execute_console_command.assert_not_called()
        self.assertFalse(self.importer.LEDGER.exists())

    def test_missing_selected_source_and_ambiguous_names(self):
        (self.stage / self.bridges[1]["file"]).unlink()
        self.assertEqual(self.importer.rows(names=("SM_Deck",)), self.bridges[:1])
        with self.assertRaisesRegex(RuntimeError, "SM_Arch"):
            self.importer.rows(groups=("Bridges",))
        self.manifest("Houses", "SM_Deck")
        with self.assertRaisesRegex(RuntimeError, "Duplicate"):
            self.importer.rows(names=("SM_Deck",))

    def test_wrong_destination_or_hull_count_never_enters_ledger(self):
        importer = self.importer
        importer.ue.StaticMesh = Mock
        importer.ue.get_editor_subsystem.return_value.get_convex_collision_count.return_value = 0
        importer.check, importer.setup, importer.slot_paths, importer.save = Mock(), Mock(), Mock(), Mock()
        wrong, incomplete = Mock(), Mock()
        wrong.get_path_name.return_value = "/Game/Shuangjin/Meshes/Bridges/SM_Other.SM_Other"
        incomplete.get_path_name.return_value = "/Game/Shuangjin/Meshes/Bridges/SM_Arch.SM_Arch"
        tasks = [Mock(), Mock()]
        tasks[0].get_objects.return_value = [wrong]
        tasks[1].get_objects.return_value = [incomplete]
        importer.import_task = Mock(side_effect=tasks)
        self.bridges[1].update(collision="hulls", hulls=1)
        ledger, failures = {}, []
        importer.import_batch([(row, self.stage / row["file"], "digest") for row in self.bridges], ledger, failures)
        self.assertIn("SM_Other", failures[0])
        self.assertIn("0 of 1 hulls", failures[1])
        importer.save.assert_not_called()
        self.assertEqual(importer.read_ledger(), {})

    def test_selected_current_and_unselected_assets_are_untouched(self):
        os.environ["SJX_NAMES"] = "SM_Arch, SM_Deck"
        row = self.bridges[0]
        ledger = {"/Game/Shuangjin/Meshes/Bridges/SM_Deck": {
            "hash": self.importer.signature(row, self.stage / row["file"]), "bound": {}},
            "/Game/Shuangjin/Meshes/Houses/SM_House": {"hash": "unchanged", "bound": {}}}
        self.importer.LEDGER.write_text(json.dumps(ledger), encoding="utf-8")

        def fail_import(items, saved, failures):
            self.assertEqual([r["name"] for r, _, _ in items], ["SM_Arch"])
            failures.append("SM_Arch: Unreal imported nothing")

        with patch.object(self.importer, "disk_file", return_value=self.importer.LEDGER), \
                patch.object(self.importer, "import_batch", side_effect=fail_import), \
                self.assertRaisesRegex(RuntimeError, "SM_Arch"):
            self.importer.main()
        self.assertEqual(self.importer.read_ledger(), ledger)

    def test_optimization_policies_for_sdf_uvs_collision_and_fallback(self):
        imp = self.importer
        # Distance fields skipped for Vista, hillside Forest/Garden beds, Plants <= 3 m, Trade/Furniture <= 1.2 m,
        # and other small wares <= 0.7 m; preserved for structures, large stalls/furniture > 1.2 m, and city hero trees.
        self.assertEqual(imp.distance_field_scale({"group": "Vista", "slots": [], "min": [0, 0, 0], "max": [90, 90, 40]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Plants", "name": "SM_Shrub_A", "slots": ["Leaf_A"], "min": [0, 0, 0], "max": [2, 2, 2.5]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Plants", "name": "SM_Tree_Camphor_A", "slots": ["Leaf_Broad"], "min": [0, 0, 0], "max": [4, 4, 6]}), 0.3)
        self.assertEqual(imp.distance_field_scale({"group": "Plants", "name": "SM_Forest_A", "slots": ["Bark", "Leaf_Broad"], "min": [0, 0, 0], "max": [6, 6, 12]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Plants", "name": "SM_Garden_Beans", "slots": ["Earth", "Leaf_Broad"], "min": [0, 0, 0], "max": [3.4, 1, 2.1]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Plants", "slots": ["Grass_Blade"], "min": [0, 0, 0], "max": [3.6, 3.2, .7]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Trade", "slots": [], "min": [0, 0, 0], "max": [0.5, 0.5, 0.5]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Trade", "slots": [], "min": [0, 0, 0], "max": [1.1, 0.8, 0.9]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Trade", "slots": [], "min": [0, 0, 0], "max": [1.6, 1.0, 1.2]}), 0.8)
        self.assertEqual(imp.distance_field_scale({"group": "Furniture", "slots": [], "min": [0, 0, 0], "max": [1.2, 0.6, 0.8]}), 0.0)
        self.assertEqual(imp.distance_field_scale({"group": "Furniture", "slots": [], "min": [0, 0, 0], "max": [1.8, 1.0, 1.0]}), 0.8)
        self.assertEqual(imp.distance_field_scale({"group": "Street", "slots": [], "min": [0, 0, 0], "max": [0.9, 0.4, 0.8]}), 0.4)
        self.assertEqual(imp.distance_field_scale({"group": "Walls", "slots": [], "min": [0, 0, 0], "max": [40, 2, 6]}), 1.01)
        self.assertEqual(imp.distance_field_scale({"group": "Bridges", "slots": [], "min": [0, 0, 0], "max": [30, 6, 5]}), 1.01)
        self.assertEqual(imp.distance_field_scale({"group": "Houses", "slots": [], "min": [0, 0, 0], "max": [30, 12, 10]}), 0.6)

        # Evergreen Vista FarTrees bind opaque MI_FarLeaf_* and skip PreserveArea; deciduous Leaf_Maple keeps MI_Leaf_Maple.
        with patch.object(imp, "exists", return_value=True):
            for slot, expected in (("Leaf_Broad", "MI_FarLeaf_Broad"), ("Leaf_Pine", "MI_FarLeaf_Pine")):
                self.assertEqual(imp.slot_material(slot, "Vista"), f"{imp.MATERIALS}/{expected}")
                self.assertEqual(imp.slot_material(slot, "Plants"), f"{imp.MATERIALS}/MI_{slot}")
            self.assertEqual(imp.slot_material("Leaf_Maple", "Vista"), f"{imp.MATERIALS}/MI_Leaf_Maple")
        self.assertFalse(imp.is_foliage({"group": "Vista", "slots": ["Bark", "Moss", "Leaf_Broad"]}))
        self.assertFalse(imp.is_foliage({"group": "Vista", "slots": ["Bark", "Moss", "Leaf_Pine"]}))
        self.assertTrue(imp.is_foliage({"group": "Vista", "slots": ["Bark", "Moss", "Leaf_Maple"]}))
        self.assertTrue(imp.is_foliage({"group": "Plants", "slots": ["Bark", "Leaf_Broad"]}))

        # Half-precision UVs for props/foliage/doors/boats; full precision for tiled architecture.
        for grp in ("Furniture", "Trade", "Street", "Plants", "Doors", "Boats"):
            self.assertFalse(imp.full_precision_uvs({"group": grp}))
        for grp in ("Houses", "Walls", "Landmarks", "Streets", "Terrain", "Bridges", "Quays", "Vista"):
            self.assertTrue(imp.full_precision_uvs({"group": grp}))

        # Doors, vertical Walls, and high Landmark roofs omit complex TriMesh; walkable structures & clutter keep drawn triangles.
        for grp in ("Doors", "Walls"):
            self.assertTrue(imp.simple_collision_only({"group": grp, "collision": "hulls", "min": [0, 0, 0], "max": [1, 0.1, 2]}))
        self.assertTrue(imp.simple_collision_only({"group": "Landmarks", "name": "SM_GrandTeahouse_Roof", "collision": "hulls"}))
        self.assertFalse(imp.simple_collision_only({"group": "Landmarks", "name": "SM_GrandTeahouse_Interior", "collision": "hulls"}))
        self.assertFalse(imp.simple_collision_only({"group": "Landmarks", "name": "SM_BlackMarketDen_Shell", "collision": "hulls"}))
        for grp in ("Plants", "Rocks", "Trade", "Street", "Furniture", "Houses"):
            self.assertFalse(imp.simple_collision_only({"group": grp, "collision": "hulls", "min": [0, 0, 0], "max": [1, 1, 1]}))
        self.assertFalse(imp.simple_collision_only({"group": "Doors", "collision": "none", "min": [0, 0, 0], "max": [1, 0.1, 2]}))

        # Fallback triangle caps: 0.0 for collision-free and simple-only meshes, bounded caps for complex and hull groups.
        self.assertEqual(imp.fallback_share({"group": "Vista", "collision": "none", "triangles": 40000}), 0.0)
        self.assertEqual(imp.fallback_share({"group": "Doors", "collision": "hulls", "triangles": 4000}), 0.0)
        self.assertEqual(imp.fallback_share({"group": "Walls", "collision": "hulls", "triangles": 80000}), 0.0)
        self.assertEqual(imp.fallback_share({"group": "Landmarks", "name": "SM_GrandTeahouse_Roof", "collision": "hulls", "triangles": 260000}), 0.0)
        self.assertAlmostEqual(imp.fallback_share({"group": "Rocks", "collision": "complex", "triangles": 60000}), 0.05)
        self.assertAlmostEqual(imp.fallback_share({"group": "Terrain", "collision": "complex", "triangles": 60000}), 0.2)
        self.assertAlmostEqual(
            imp.fallback_share({"group": "Terrain", "collision": "complex", "triangles": 6000, "max": [0, 0, -0.5]}),
            0.25,
        )
        self.assertAlmostEqual(
            imp.fallback_share({"group": "Terrain", "collision": "complex", "triangles": 60000, "max": [0, 0, 0.03]}),
            0.2,
        )
        self.assertAlmostEqual(imp.fallback_share({"group": "Streets", "name": "SM_Paving_01_01", "collision": "complex", "triangles": 60000}), 0.2)
        self.assertAlmostEqual(imp.fallback_share({"group": "Streets", "name": "SM_Stair_ST01", "collision": "complex", "triangles": 60000}), 0.2)
        self.assertAlmostEqual(imp.fallback_share({"group": "Quays", "name": "SM_Quay_BK06_00", "collision": "complex", "triangles": 60000}), 0.1)
        self.assertAlmostEqual(imp.fallback_share({"group": "Quays", "name": "SM_HaulSteps", "collision": "complex", "triangles": 60000}), 0.2)
        for grp in ("Bridges", "Works"):
            self.assertAlmostEqual(imp.fallback_share({"group": grp, "collision": "complex", "triangles": 60000}), 0.2)
        for grp, cap in (("Houses", 8000), ("Landmarks", 12000), ("Rocks", 3000),
                         ("Streets", 10000), ("Quays", 6000), ("Works", 6000),
                         ("Furniture", 2000), ("Trade", 2000), ("Street", 2000), ("Plants", 2000)):
            with self.subTest(hulls_group=grp):
                self.assertAlmostEqual(
                    imp.fallback_share({"group": grp, "collision": "hulls", "triangles": 50000}), cap / 50000)
                self.assertEqual(imp.fallback_share({"group": grp, "collision": "hulls", "triangles": cap // 2}), 1.0)
        for name in ("SM_GrandTeahouse_Interior", "SM_BlackMarketDen_Shell", "SM_SignalTower_Shell"):
            with self.subTest(landmark_walkable=name):
                self.assertAlmostEqual(
                    imp.fallback_share({"group": "Landmarks", "name": name,
                                        "collision": "hulls", "triangles": 160000}), 24000 / 160000)
        self.assertAlmostEqual(
            imp.fallback_share({"group": "Landmarks", "name": "SM_GrandTeahouse_Fixtures",
                                "collision": "hulls", "triangles": 40000}), 12000 / 40000)
        self.assertEqual(imp.fallback_share({"group": "Houses", "collision": "hulls", "triangles": 0}), 1.0)
        self.assertEqual(imp.fallback_share({"group": "Houses", "collision": "hulls", "triangles": -10}), 1.0)

    def test_reconfigure_mode_updates_existing_assets_in_place_without_fbx_import(self):
        os.environ["SJX_RECONFIGURE"] = "1"
        os.environ["SJX_NAMES"] = "SM_Deck"
        reconfigured = []

        def fake_reconfig(items, ledger, failures):
            for row, _, digest in items:
                reconfigured.append(row["name"])
                ledger[f"/Game/Shuangjin/Meshes/{row['group']}/{row['name']}"] = {"hash": digest, "bound": {}}

        with patch.object(self.importer, "disk_file", return_value=self.importer.LEDGER), \
                patch.object(self.importer, "reconfigure_batch", side_effect=fake_reconfig), \
                patch.object(self.importer, "import_batch") as full_import:
            self.importer.LEDGER.write_text("{}", encoding="utf-8")
            self.importer.main()
        self.assertEqual(reconfigured, ["SM_Deck"])
        full_import.assert_not_called()


if __name__ == "__main__":
    unittest.main()
