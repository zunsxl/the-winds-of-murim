"""Exercise the package and viewport gates without starting Unreal or touching real output."""
from __future__ import annotations

import hashlib
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import package
from tools.shuangjin.engine.views import pose


class PackageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root / "archive"
        self.logs = self.root / "Saved/Crossings/logs"
        self.logs.mkdir(parents=True)
        self.source = self.root / "Content/Data/Crossings/Atmosphere.json"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"{}")
        self.code = self.root / "Source/MurimGame/Weather.cpp"
        self.code.parent.mkdir(parents=True)
        self.code.write_bytes(b"int rain = 1;\r\n")
        self.facts = dict(commit="a" * 40, mapSha256="b" * 64, atmosphereSha256=package.file_hash(self.source),
                          cityInputsSha256="c" * 64)
        self.view = "SJ-01-crown"
        self.game = self.target / package.GAME
        self.png = self.game / "Saved/PlaytestCaptures" / package.shot_name(self.view, "noon", "low")
        changes = patch.multiple(package, ROOT=self.root, LOGS=self.logs, SHOTS=self.root / "shots",
                                 RECEIPT=self.logs.parent / "package.json", archive=lambda: self.target,
                                 map_is_inspected=lambda: True, build_facts=lambda: dict(self.facts),
                                 env_local=lambda: {"TWOM_UE_DDC_DIR": "ddc", "UE_ROOT": "ue", "UE_UAT": "uat"},
                                 strip_editor_litter=lambda: None)
        changes.start()
        self.addCleanup(changes.stop)

    @staticmethod
    def fill(candidate):
        for name in (package.EXE, package.PAK + ".utoc", package.PAK + ".ucas", package.PAK + ".pak",
                     package.GAME + "/Content/Data/Crossings/Atmosphere.json"):
            path = candidate / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"{}")

    def cook(self, command, log, cwd, env):
        self.assertEqual(self.root, cwd)
        self.assertIn(f"-project={self.root / 'TheWindsOfMurim.uproject'}", command)
        candidate = next(Path(c.split("=", 1)[1]) for c in command if c.startswith("-archivedirectory="))
        staged = next(Path(c.split("=", 1)[1]) for c in command if c.startswith("-stagingdirectory="))
        self.assertFalse(candidate.exists())
        self.assertFalse(staged.exists())
        self.fill(staged)
        self.fill(candidate)
        log.write_text("BUILD SUCCESSFUL\nAutomationTool exiting with ExitCode=0 (Success)")
        return 0

    def listing(self, command, **kwargs):
        self.assertTrue(kwargs["check"])
        target = Path(command[-1].split("=", 1)[1])
        names = [f"../../../TheWindsOfMurim/Content/{name}.uasset" for name in package.NEEDED]
        target.write_text("\n".join(names))

    def make_package(self):
        with patch.object(package, "run_logged", side_effect=self.cook) as runner, \
                patch.object(package.subprocess, "run", side_effect=self.listing):
            self.assertEqual(0, package.build(False, True))
            self.assertIn("-AdditionalCookerOptions=-SkipZenStore", runner.call_args.args[0])
            self.assertIn("-ddc=InstalledNoZenLocalFallback", runner.call_args.args[0])

    def test_non_zen_cook_respects_external_cache_without_duplicate_windows_keys(self):
        inherited = {"UE-LOCALDATACACHEPATH": "D:/Isolated Cache", "OTHER": "keep"}
        with patch.object(package.os, "environ", inherited), \
                patch.object(package, "run_logged", side_effect=self.cook) as runner:
            self.assertEqual(0, package.cook(self.root / "stage", self.target, False, True))
        command, _, _, environment = runner.call_args.args
        self.assertIn("-AdditionalCookerOptions=-SkipZenStore", command)
        self.assertIn("-ddc=InstalledNoZenLocalFallback", command)
        self.assertEqual({"UE-LOCALDATACACHEPATH": "D:/Isolated Cache", "OTHER": "keep"}, environment)
        self.assertIsNot(environment, inherited)

    def test_first_build_creates_missing_isolated_stage_parent(self):
        self.target = self.root / "isolated build" / "fresh" / "archive"
        self.assertFalse(self.target.parent.exists())
        self.make_package()
        self.assertTrue((self.target / package.EXE).is_file())
        self.assertTrue(package.verify()["packaged"])

    def test_default_cook_uses_configured_cache_and_default_graph(self):
        local = {"TWOM_UE_DDC_DIR": "D:/Shared Cache", "UE_UAT": "uat"}
        with patch.object(package.os, "environ", {}), patch.object(package, "env_local", return_value=local), \
                patch.object(package, "run_logged", side_effect=self.cook) as runner:
            self.assertEqual(0, package.cook(self.root / "stage", self.target, False, False))
            self.assertEqual({}, package.os.environ)
        command, _, _, environment = runner.call_args.args
        self.assertFalse(any(c.startswith(("-ddc=", "-AdditionalCookerOptions=")) for c in command))
        self.assertEqual({"UE-LocalDataCachePath": r"D:\Shared Cache"}, environment)

    def test_failed_or_truncated_cook_cannot_reuse_previous_package(self):
        self.make_package()
        for code in (1, 0):
            with self.subTest(code=code), patch.object(package, "run_logged", return_value=code), \
                    patch.object(package, "check_container") as check:
                (self.logs / "package.log").write_text("Missing Zen chunks")
                self.assertNotEqual(0, package.build(False))
                check.assert_not_called()
                self.assertTrue((self.target / package.EXE).is_file())
                with self.assertRaisesRegex(ValueError, "receipt"):
                    package.verify()

    def test_ac013_rejects_old_map_and_missing_new_content(self):
        for listing in ("", "/Content/Maps/L_Shuangjin.umap"):
            def bad_index(command, **kwargs):
                path = Path(command[-1].split("=", 1)[1])
                if listing:
                    self.listing(command, **kwargs)
                path.write_text((path.read_text() if listing else "") + listing)
            with self.subTest(listing=listing), patch.object(package.subprocess, "run", side_effect=bad_index):
                with self.assertRaisesRegex(ValueError, "cook gaps"):
                    package.check_container({"UE_ROOT": "ue"}, self.target)

    def test_empty_partial_changed_or_stale_payload_rejected(self):
        self.make_package()
        facts = package.verify()
        self.assertEqual(facts["packageBytes"], 10)
        self.assertEqual(facts["gameModuleSha256"], package.file_hash(self.target / package.EXE))
        self.facts["mapSha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "map"):
            package.verify()
        self.facts["mapSha256"] = facts["mapSha256"]
        for name, content in ((package.EXE, b""), (package.PAK + ".ucas", b"xx"),
                              (package.GAME + "/Content/Data/Crossings/Atmosphere.json", b"xx")):
            with self.subTest(name=name):
                path = self.target / name
                path.write_bytes(content)
                with self.assertRaises(ValueError):
                    package.verify()
                path.write_bytes(b"{}")
        (self.target / (package.PAK + ".utoc")).unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            package.verify()

    def test_success_exit_cannot_publish_a_partial_copy_of_the_stage(self):
        def partial(staged, candidate, *args):
            self.fill(staged)
            self.fill(candidate)
            (candidate / (package.PAK + ".ucas")).write_bytes(b"{")
            return 0

        with patch.object(package, "cook", side_effect=partial), self.assertRaisesRegex(ValueError, "staged"):
            package.build(False)
        self.assertFalse(package.RECEIPT.exists())
        self.assertFalse(self.target.exists())

    def test_same_map_with_new_assets_blocks_cook_verification_and_shots(self):
        original = dict(self.facts)
        changed = dict(self.facts, cityInputsSha256="e" * 64)
        with patch.object(package, "build_facts", side_effect=[original, changed]), \
                self.assertRaisesRegex(ValueError, "city inputs"):
            self.make_package()
        self.assertFalse(package.RECEIPT.exists())
        self.make_package()
        with patch.object(package, "build_facts", return_value=changed), \
                self.assertRaisesRegex(ValueError, "city inputs"):
            package.verify()
        with patch.object(package, "build_facts", side_effect=[original, changed]), \
                patch.object(package, "run_logged", side_effect=self.capture), \
                self.assertRaisesRegex(ValueError, "city inputs"):
            package.shots([self.view], ["noon"], "low")
        self.assertFalse((package.SHOTS / "packaged-low" / f"{self.view}__noon.png").exists())

    def test_overlay_verifies_same_source_across_heads_and_line_endings(self):
        self.make_package()
        build_head = self.facts["commit"]
        self.facts["commit"] = "f" * 40
        self.code.write_bytes(b"int rain = 1;\n")
        receipt = package.verify()
        expected = '{"Source/MurimGame/Weather.cpp":"' + package.file_hash(self.code) + '"}'
        self.assertEqual(receipt["sourceSha256"], hashlib.sha256(expected.encode()).hexdigest())
        self.assertEqual(receipt["commit"], build_head)
        self.assertNotEqual(receipt["commit"], self.facts["commit"])
        self.code.with_suffix(".h").write_bytes(b"new overlay header")
        with self.assertRaisesRegex(ValueError, "Source"):
            package.verify()

    def test_source_changes_during_cook_or_after_publication_invalidate_package(self):
        def change_source(command, *args):
            self.code.write_bytes(b"int rain = 2;\n")
            return self.cook(command, *args)

        with patch.object(package, "run_logged", side_effect=change_source), \
                patch.object(package.subprocess, "run", side_effect=self.listing), \
                self.assertRaisesRegex(ValueError, "Source"):
            package.build(False)
        self.assertFalse(package.RECEIPT.exists())
        self.make_package()
        self.code.write_bytes(b"int rain = 3;\n")
        with self.assertRaisesRegex(ValueError, "Source"):
            package.verify()
        self.code.unlink()
        with self.assertRaisesRegex(ValueError, "missing project Source"):
            package.source_digest()

    def test_transfer_must_contain_only_the_complete_verified_payload(self):
        self.make_package()
        path = self.root / "pkg.tar"
        with tarfile.open(path, "w"):
            pass
        with self.assertRaisesRegex(ValueError, "missing"):
            package.verify(path)
        with tarfile.open(path, "w") as bundle:
            bundle.add(self.target / "Windows", "Windows")
        package.verify(path)
        with tarfile.open(path, "a") as bundle:
            bundle.add(self.source, package.GAME + "/Saved/log.txt")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            package.verify(path)

    def capture(self, command, log, game):
        self.assertEqual(self.game, game)
        self.assertEqual(str(self.target / package.EXE), command[0])
        self.assertFalse(any(c.startswith("-project=") for c in command))
        self.assertIn("-PlaytestScript=Saved/Crossings/noon.json", command)
        self.assertNotIn(package.MAP, command)
        self.assertIn("-ForceSeed=20260101", command)
        self.assertIn("-Deterministic", command)
        run_id = next(c.split("=", 1)[1] for c in command if c.startswith("-PlaytestRunId="))
        label = "packaged-low" if "-RenderOffscreen" in command else "packaged-viewport-low"
        self.assertIn(f"-MurimPlaytestIni=Saved/Playtest/{label}_{run_id}.ini", command)
        script = json.loads((game / "Saved/Crossings/noon.json").read_text())
        self.assertEqual("toggle_hud" in [s["op"] for s in script["steps"]], "-RenderOffscreen" in command)
        self.png.parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (1920, 1080), 100).save(self.png)
        x, y, z, yaw, pitch = pose(self.view)
        meta = dict(schemaVersion=1, checkId=script["id"], filename=self.png.name, packaged=True,
                    seed="20260101", runId=run_id, renderScalePct=100, scalabilityLevel=0,
                    captureMethod="offscreenViewport" if "-RenderOffscreen" in command else "playerViewport",
                    effectivePreset="Low", graphicsQualityPreset="Low", activeUpscalerRenderer="TSR",
                    expectedWidth=1920, expectedHeight=1080, observedViewportWidth=1920, observedViewportHeight=1080,
                    observedBackbufferWidth=1920, observedBackbufferHeight=1080, screenPercentageActual=100,
                    lensBlocked=False, clock=dict(year=1, season=0, day=3, tickInDay=21608),
                    weather=dict(state="Clear", rain=0, snow=0, blendAlpha=1),
                    cameraPose=dict(eyeXCm=x, eyeYCm=y, eyeZCm=z, pitchDeg=pitch, yawDeg=yaw, fovDeg=75),
                    wetness=0, puddle=0, sunSimDeg=53, sunRenderedDeg=53, sunLux=8, ev100=0)
        package.write(self.png.with_suffix(".meta.json"), meta)
        log.write_text(f"Bringing World {package.MAP}.L_ShuangjinCrossings\nPlaytest script finished: PASS")
        return 0

    def test_viewport_and_offscreen_do_not_overwrite_each_other(self):
        self.make_package()
        with patch.object(package, "run_logged", side_effect=self.capture), patch.object(package, "compare") as compare:
            for viewport in (False, True):
                self.assertEqual(0, package.shots([self.view], ["noon"], "low", viewport))
            compare.assert_called_once()
        for folder in ("packaged-low", "packaged-viewport-low"):
            output = package.SHOTS / folder
            self.assertTrue((output / "raw" / self.png.with_suffix(".meta.json").name).is_file())
            self.assertTrue((output / f"{self.view}__noon.png").is_file())

    def test_stale_png_and_sidecar_do_not_survive_a_failed_run(self):
        self.make_package()
        self.png.parent.mkdir(parents=True)
        self.png.write_bytes(b"old")
        self.png.with_suffix(".meta.json").write_bytes(b"old")
        with patch.object(package, "run_logged", return_value=1) as runner:
            (self.logs / "packaged-low-noon.log").write_text("")
            self.assertNotEqual(0, package.shots([self.view], ["noon", "rain"], "low"))
            runner.assert_called_once()
        self.assertFalse(self.png.exists())
        self.assertFalse(self.png.with_suffix(".meta.json").exists())

    def test_viewport_rejects_fallback_and_mismatched_telemetry(self):
        self.make_package()

        for key, wrong in (("captureMethod", "sceneCapture"), ("runId", "stale"), ("seed", "1"),
                           ("scalabilityLevel", -1), ("packaged", False)):
            def mismatch(command, log, game):
                self.capture(command, log, game)
                meta = self.png.with_suffix(".meta.json")
                package.write(meta, dict(json.loads(meta.read_text()), **{key: wrong}))
                return 0

            with self.subTest(key=key), patch.object(package, "run_logged", side_effect=mismatch):
                with self.assertRaises(ValueError):
                    package.shots([self.view], ["noon"], "low", True)

    def test_wrong_map_failed_script_or_rejected_settings_blocks_capture(self):
        self.make_package()
        for result in ("Bringing World /Game/Maps/L_Shuangjin.L_Shuangjin\nPlaytest script finished: PASS",
                       f"Bringing World {package.MAP}.L_ShuangjinCrossings\nPlaytest script finished: FAIL",
                       f"Bringing World {package.MAP}.L_ShuangjinCrossings\nRejected invalid -MurimPlaytestIni argument"
                       "\nPlaytest script finished: PASS"):
            with self.subTest(result=result), patch.object(package, "run_logged", return_value=0):
                (self.logs / "packaged-low-noon.log").write_text(result)
                self.assertNotEqual(0, package.shots([self.view], ["noon"], "low"))

    def test_invalid_conditions_do_not_silently_pass(self):
        for conditions in ([], [""], ["noon", "rani"], ["noon", "noon"], ["rain-not-a-control"]):
            with self.subTest(conditions=conditions), self.assertRaises(ValueError):
                package.shots([self.view], conditions, "low")


if __name__ == "__main__":
    unittest.main()
