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
        self.assertEqual((hero.plan("axes"), hero.plan("export")), ([["axes"]], [["export"]]))  # never part of a full run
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
    @unittest.skipUnless(hero.PINS.is_file(), "The pinned study is not here. Fetch ArtSource with Git LFS")
    def test_every_texture_is_pinned(self):
        pins = hero.pins()
        files = hero.texture_files()
        self.assertEqual(len(files), 13)
        for name, path in files.items():
            self.assertIn(path.relative_to(ROOT).as_posix(), pins, name)
            self.assertEqual(path.stem, name)

    @unittest.skipUnless(hero.PINS.is_file(), "The pinned study is not here. Fetch ArtSource with Git LFS")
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


def proof_of(assets, md5="aa"):
    names = iter(assets.items())
    (mesh, mesh_sha), (skeleton, skeleton_sha) = next(names), next(names)
    return {"passed": True, "errors": [], "fbx": {"md5": md5},
            "gameAsset": {"mesh": {"asset": mesh, "sha256": mesh_sha}, "skeleton": {"asset": skeleton, "sha256": skeleton_sha},
                          "textures": {name: {"sha256": sha} for name, sha in names}}}


class Proven(unittest.TestCase):
    ASSETS = {"SK": "1", "SKEL": "2", "T_a": "3"}

    def test_the_asset_the_proof_read_passes_whatever_it_came_from(self):
        self.assertEqual(hero.unproven(proof_of(self.ASSETS), self.ASSETS, "older file"), [])

    def test_another_mesh_passes_only_if_imported_from_the_proven_file(self):
        new = {**self.ASSETS, "SK": "9"}
        self.assertEqual(hero.unproven(proof_of(self.ASSETS), new, "aa"), [])
        self.assertEqual(len(hero.unproven(proof_of(self.ASSETS), new, "bb")), 1)

    def test_changed_missing_and_unknown_assets_fail(self):
        proof = proof_of(self.ASSETS)
        self.assertEqual(len(hero.unproven(proof, {**self.ASSETS, "SKEL": "9"}, "aa")), 1)
        self.assertEqual(len(hero.unproven(proof, {**self.ASSETS, "T_a": "9"}, "aa")), 1)
        self.assertEqual(len(hero.unproven(proof, {"SK": "1", "SKEL": "2"}, "aa")), 1)
        self.assertEqual(len(hero.unproven(proof, {**self.ASSETS, "T_b": "4"}, "aa")), 1)

    def test_a_failed_or_missing_proof_fails(self):
        self.assertTrue(hero.unproven({}, self.ASSETS, "aa"))
        self.assertTrue(hero.unproven({**proof_of(self.ASSETS), "passed": False}, self.ASSETS, "aa"))


FBX = hero.STAGE / "SK_HuaYan.fbx"
CONTENT = ROOT / "Content/Characters/HuaYan"
HAS_STAGING = FBX.is_file() and all(p.is_file() for p in hero.texture_files().values())
HAS_CONTENT = (CONTENT / "SK_HuaYan.uasset").is_file()


@unittest.skipUnless(PROOF.is_file(), "No costume_proof.json here. Fetch ArtSource with Git LFS to run this check")
class Evidence(unittest.TestCase):
    def setUp(self):
        self.proof = json.loads(PROOF.read_text(encoding="utf8"))

    def test_the_proof_passed_and_refused_every_wrong_copy(self):
        self.assertTrue(self.proof["passed"])
        self.assertEqual(self.proof["errors"], [])
        self.assertGreaterEqual(len(self.proof["wrongCopiesRefused"]), 9)
        self.assertTrue(all(self.proof["wrongCopiesRefused"].values()), self.proof["wrongCopiesRefused"])
        self.assertEqual(self.proof["joints"]["kept"], hero.JOINTS)
        stored = self.proof["gameAsset"]["stored"]
        self.assertEqual(stored["changedWeights"]["anywhereElse"], 0)
        for side in ("againstApprovedBlend", "againstApprovedFbx"):
            self.assertLessEqual(stored[side]["maxPositionDeltaMm"], self.proof["limitMm"])
            self.assertEqual([stored[side][k] for k in ("changedUvFaces", "changedSlots", "unknownFaces")], [0, 0, 0])
        self.assertEqual(len(self.proof["gameAsset"]["textures"]), 13)
        self.assertEqual({row["changedPixels"] for row in self.proof["gameAsset"]["textures"].values()}, {0})

    @unittest.skipUnless(HAS_STAGING, "Staging is not here. Fetch it with Git LFS to check the exported files")
    def test_staged_files_are_the_proven_ones_and_name_no_folder(self):
        self.assertEqual(self.proof["sha256"][FBX.name], hero.digest(FBX))
        for name in ("SK_HuaYan.fbx", "SK_HuaYan_Collision.fbx"):
            self.assertNotIn(str(Path.home()).encode(), (hero.STAGE / name).read_bytes(), name)

    @unittest.skipUnless(HAS_CONTENT, "Content is not here. Fetch it with Git LFS to check the game assets")
    def test_game_assets_are_the_proven_ones(self):
        files = [CONTENT / "SK_HuaYan.uasset", CONTENT / "SKEL_HuaYan.uasset", *sorted((CONTENT / "Textures").glob("*.uasset"))]
        found = {f.relative_to(ROOT).as_posix(): hero.digest(f) for f in files}
        self.assertEqual(hero.unproven(self.proof, found, "not read here"), [])

    @unittest.skipUnless(hero.REPORT.is_file(), "No unreal.json here. Fetch Staging or run the verify step")
    def test_reopened_assets_are_the_proven_ones(self):
        report = json.loads(hero.REPORT.read_text(encoding="utf8"))
        self.assertEqual((report["validation"], report["faults"]), ("reopened", []))
        self.assertEqual(report["joints"]["original"], hero.JOINTS)
        self.assertEqual(set(report["materials"]), set(hero.SLOTS))
        self.assertTrue(report["limbGirth"]["passed"], report["limbGirth"]["worst"])
        self.assertEqual(hero.unproven(self.proof, report["assetSha256"], report["meshImportedFromMd5"]), [])


if __name__ == "__main__":
    unittest.main()
