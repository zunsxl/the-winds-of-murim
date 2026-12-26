"""Check the hero importer's plan, sources and records without starting Unreal or Blender."""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "tools/dcc/hero/character")]

import import_hero_character as hero  # noqa: E402

PROOF = ROOT / "ArtSource/Characters/HuaYanHero/costume_proof.json"


class Plan(unittest.TestCase):
    def test_verification_gets_its_own_editor(self):
        self.assertEqual(hero.plan(""), [["mesh", "physics", "textures", "materials"], ["verify"]])
        self.assertEqual(hero.plan("verify,mesh"), [["mesh"], ["verify"]])
        self.assertEqual(hero.plan("materials"), [["materials"]])
        self.assertEqual(hero.plan("axes"), [["axes"]])  # never part of a full run
        with self.assertRaises(SystemExit):
            hero.plan("mesh,paint")

    def test_first_failed_session_stops_the_rest(self):
        with mock.patch.object(hero, "check_sources"), mock.patch.object(hero, "launch", return_value=False) as launch:
            self.assertEqual(hero.main(""), 1)
        launch.assert_called_once()


class Rotation(unittest.TestCase):
    def test_wrong_joint_axes_are_seen_and_rounding_is_not(self):
        half = 2 ** -.5
        self.assertAlmostEqual(hero.degrees_apart((0, 0, 0, 1), (0, 0, half, half)), 90., places=6)
        self.assertAlmostEqual(hero.degrees_apart((.5, .5, .5, .5), (0, 0, 0, 1)), 120., places=6)
        self.assertEqual(hero.degrees_apart((0, 0, half, half), (0, 0, -half, -half)), 0.)
        self.assertLess(hero.degrees_apart((0, 0, .707107, .707107), (0, 0, .707106, .707108)), .001)


class Sources(unittest.TestCase):
    def test_every_texture_is_pinned(self):
        pins = hero.pins()
        files = hero.texture_files()
        self.assertEqual(len(files), 13)
        for name, path in files.items():
            self.assertIn(path.relative_to(ROOT).as_posix(), pins, name)
            self.assertEqual(path.stem, name)

    def test_a_changed_texture_stops_the_import(self):
        with mock.patch.object(hero, "digest", return_value="0" * 64), self.assertRaises(SystemExit) as stop:
            hero.check_sources()
        self.assertIn("Approved textures changed", str(stop.exception))

    def test_texture_settings(self):
        self.assertEqual(hero.texture_settings("T_HuaYan_Body_D"),
                         {"srgb": True, "flip_green_channel": False, "compression": "TC_BC7"})
        self.assertEqual(hero.texture_settings("T_HuaYan_Body_N"),
                         {"srgb": False, "flip_green_channel": True, "compression": "TC_NORMALMAP"})
        for mask in ("T_HuaYan_Body_ORM", "T_HuaYan_Body_MSK"):
            self.assertEqual(hero.texture_settings(mask),
                             {"srgb": False, "flip_green_channel": False, "compression": "TC_MASKS"})

    def test_slots_have_textures(self):
        for slot, (material, family) in hero.SLOTS.items():
            self.assertTrue(slot.startswith("M_SJ_"))
            self.assertTrue(material.startswith("MI_HuaYan_"))
            self.assertIn(family, hero.TEXTURES)


class Evidence(unittest.TestCase):
    def test_costume_proof_covers_the_staged_rig(self):
        proof = json.loads(PROOF.read_text(encoding="utf8"))
        self.assertEqual(proof["errors"], [])
        self.assertTrue(proof["passed"])
        fbx = ROOT / "Staging/Characters/HuaYan/SK_HuaYan.fbx"
        self.assertEqual(proof["sha256"][fbx.name], hero.digest(fbx))
        for mesh in proof["meshes"].values():
            self.assertLessEqual(mesh["maxPositionDeltaMm"], proof["limitMm"])
            self.assertEqual((mesh["changedUvCorners"], mesh["changedSlots"], mesh["changedWeights"]["anywhereElse"]),
                             (0, 0, 0))
        self.assertEqual(proof["joints"]["kept"], hero.JOINTS)
        for name in ("SK_HuaYan.fbx", "SK_HuaYan_Collision.fbx"):
            self.assertNotIn(str(Path.home()).encode(), (hero.STAGE / name).read_bytes(), name)

    def test_reopened_assets_match_the_sources(self):
        report = json.loads(hero.REPORT.read_text(encoding="utf8"))
        self.assertEqual((report["validation"], report["faults"]), ("reopened", []))
        self.assertEqual(report["joints"]["original"], hero.JOINTS)
        self.assertEqual(set(report["materials"]), set(hero.SLOTS))
        self.assertTrue(report["limbGirth"]["passed"], report["limbGirth"]["worst"])
        for name in ("SK_HuaYan.fbx", "SK_HuaYan_Collision.fbx"):
            self.assertEqual(report["sourceSha256"][name], hero.digest(hero.STAGE / name), name)
        for path in hero.texture_files().values():
            self.assertEqual(report["sourceSha256"][path.name], hero.digest(path), path.name)


if __name__ == "__main__":
    unittest.main()
