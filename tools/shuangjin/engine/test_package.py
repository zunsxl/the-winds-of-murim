"""Exercise the package and viewport gates without starting Unreal or touching real output."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import motion_pass, package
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
        (self.root / "TheWindsOfMurim.uproject").write_bytes(b"{}")
        self.facts = dict(commit="a" * 40, mapSha256="b" * 64, atmosphereSha256=package.file_hash(self.source),
                          cityInputsSha256="c" * 64)
        self.view = "SJ-01-crown"
        self.game = self.target / package.GAME
        self.png = self.game / "Saved/PlaytestCaptures" / package.shot_name(self.view, "noon", "low")
        changes = patch.multiple(package, ROOT=self.root, LOGS=self.logs, SHOTS=self.root / "shots",
                                 RECEIPT=self.logs.parent / "package.json",
                                 COMPILED=self.logs.parent / "compiled.json", archive=lambda: self.target,
                                 stale=lambda root: "", map_is_inspected=lambda: True,
                                 build_facts=lambda: dict(self.facts),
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

    binary = b"{}"  # what the compiler last left in Binaries, staged as the game's executable

    def cook(self, command, log, cwd, env):
        self.assertEqual(self.root, cwd)
        self.assertIn(f"-project={self.root / 'TheWindsOfMurim.uproject'}", command)
        candidate = next(Path(c.split("=", 1)[1]) for c in command if c.startswith("-archivedirectory="))
        staged = next(Path(c.split("=", 1)[1]) for c in command if c.startswith("-stagingdirectory="))
        self.assertFalse(candidate.exists())
        self.assertFalse(staged.exists())
        self.fill(staged)
        self.fill(candidate)
        built = self.root / "Binaries/Win64/TheWindsOfMurim.exe"
        if "-build" in command:
            built.parent.mkdir(parents=True, exist_ok=True)
            built.write_bytes(self.binary)
        for tree in (staged, candidate):
            (tree / package.EXE).write_bytes(built.read_bytes() if built.is_file() else b"{}")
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

    def repackage(self, skip_build=True):
        with patch.object(package, "run_logged", side_effect=self.cook), \
                patch.object(package.subprocess, "run", side_effect=self.listing):
            return package.build(skip_build)

    def test_skip_build_reuses_only_the_executable_and_source_of_the_last_full_build(self):
        with self.assertRaisesRegex(ValueError, "full build"):  # nothing was ever compiled here
            self.repackage()
        self.make_package()
        self.assertEqual(self.repackage(), 0)
        self.assertTrue(package.verify()["packaged"])
        self.code.write_bytes(b"int rain = 2;\n")
        with self.assertRaisesRegex(ValueError, "Source changed since the last full build"):
            self.repackage()
        self.assertFalse(package.RECEIPT.exists())
        self.code.write_bytes(b"int rain = 1;\n")
        self.assertEqual(self.repackage(), 0)
        built = self.root / "Binaries/Win64/TheWindsOfMurim.exe"
        built.write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "executable"):
            self.repackage()
        self.assertFalse(package.RECEIPT.exists())

    def test_an_editor_older_than_the_source_may_not_cook(self):
        with patch.object(package, "stale", return_value="Source changed since the editor modules were compiled"), \
                patch.object(package, "run_logged") as runner:
            self.assertNotEqual(package.build(False), 0)
        runner.assert_not_called()
        self.assertFalse(package.RECEIPT.exists())

    def test_a_failed_full_build_cannot_lend_its_leftovers_to_skip_build(self):
        self.make_package()
        with patch.object(package, "run_logged", return_value=1):
            (self.logs / "package.log").write_text("error C2143")
            self.assertNotEqual(package.build(False), 0)
        with self.assertRaisesRegex(ValueError, "full build"):
            self.repackage()

    def test_packaged_control_that_was_not_applied_is_rejected(self):
        self.make_package()
        meta = dict(schemaVersion=1)
        with patch.object(package, "check_still"), self.assertRaisesRegex(ValueError, "scaleFigure"):
            path = self.root / "frame.png"
            package.write(path.with_suffix(".meta.json"), dict(meta, packaged=True, captureMethod="offscreenViewport",
                          runId="r", seed="20260101", renderScalePct=100, scalabilityLevel=0,
                          overrides=dict(scaleFigure=False)))
            package.check_frame(path, "id", self.view, "noon-figure", "low", False, "r")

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

    def first_run(self):
        name, (size, digest) = next(iter(package.FIRST_RUN.items()))
        written = b"[Manifest]\r\nVersion=2\r\n\r\n"
        self.assertEqual((size, digest), (len(written), hashlib.sha256(written).hexdigest()))
        path = self.target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(written)
        return path

    def test_first_start_settings_file_is_accepted_by_exact_path_and_bytes_only(self):
        self.make_package()
        clean = package.verify()
        path = self.first_run()
        self.assertEqual(package.verify(), clean)
        written = path.read_bytes()
        for content in (written.replace(b"2", b"3"), written.replace(b"\r\n", b"\n"), written + b"\r\n", b""):
            with self.subTest(content=content):
                path.write_bytes(content)
                with self.assertRaisesRegex(ValueError, "package changed"):
                    package.verify()
        path.write_bytes(written)
        package.verify()
        for other in (path.with_name("Engine.ini"), path.parents[1] / "Manifest.ini",
                      self.target / "Windows/Engine/Config/Manifest.ini", self.target / "Windows/Manifest.ini"):
            with self.subTest(other=other.name):
                other.parent.mkdir(parents=True, exist_ok=True)
                other.write_bytes(written)
                with self.assertRaisesRegex(ValueError, "package changed"):
                    package.verify()
                other.unlink()
        (self.target / package.EXE).write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "package changed"):
            package.verify()

    def test_first_start_settings_file_never_ships(self):
        self.make_package()
        path = self.first_run()
        bundle_path = self.root / "played.tar"
        with tarfile.open(bundle_path, "w") as bundle:
            bundle.add(self.target / "Windows", "Windows")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            package.verify(bundle_path)
        for tree in ("stage", "archive"):
            def played(staged, candidate, *args):
                self.fill(staged)
                self.fill(candidate)
                stray = (staged if tree == "stage" else candidate) / path.relative_to(self.target)
                stray.parent.mkdir(parents=True)
                stray.write_bytes(path.read_bytes() if tree == "stage" else b"other bytes")
                return 0

            with self.subTest(tree=tree), patch.object(package, "cook", side_effect=played), \
                    patch.object(package.subprocess, "run", side_effect=self.listing), \
                    self.assertRaisesRegex(ValueError, f"{tree} contains a first-run file"):
                package.build(False)
            self.assertFalse(package.RECEIPT.exists())

    def test_rebuild_after_playing_replaces_the_played_package(self):
        self.make_package()
        path = self.first_run()
        self.make_package()
        self.assertFalse(path.exists())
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
        self.assertIn("-nosplash", command)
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

    def test_comparison_needs_an_editor_frame_of_the_same_map(self):
        self.make_package()
        facts = package.verify()
        name = f"{self.view}__noon.png"
        plain = package.SHOTS / "low" / name
        plain.parent.mkdir(parents=True)
        self.assertIsNone(package.uncooked(name, "low", facts))
        Image.new("L", (1920, 1080), 90).save(plain)
        self.assertIsNone(package.uncooked(name, "low", facts))
        for build, found in ((dict(facts, mapSha256="0" * 64), None), (facts, plain)):
            package.write(plain.with_suffix(".json"), {"build": build})
            self.assertEqual(package.uncooked(name, "low", facts), found)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(package, "run_logged", side_effect=self.capture):
            self.assertEqual(0, package.shots([self.view], ["noon"], "low"))
        self.assertIn("compared 1 of 1", out.getvalue())
        self.assertNotIn("editor frames of this map are missing", out.getvalue())
        self.assertTrue((package.SHOTS / "packaged-compare-low-0.jpg").is_file())
        plain.unlink()
        with contextlib.redirect_stdout(out), patch.object(package, "run_logged", side_effect=self.capture):
            self.assertEqual(0, package.shots([self.view], ["noon"], "low"))
        self.assertIn(f"capture.py --preset low --views {self.view} --conditions noon", out.getvalue())
        self.assertIn("compared 0 of 1", out.getvalue())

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

    def test_motion_uses_the_verified_game_and_collects_the_same_script_and_receipt(self):
        self.facts["dirty"] = False
        self.make_package()
        receipt = package.verify()

        def record(command, log, game):
            self.assertEqual(game, self.game)
            self.assertEqual(command[0], str(self.target / package.EXE))
            self.assertNotIn("-game", command)
            self.assertNotIn(package.MAP, command)
            for flag in ("-RenderOffscreen", "-MurimNoCursorWarp", "-nosplash", "-PlaytestFrameMetadata",
                         "-PlaytestAsyncPng", "-fps=30"):
                self.assertIn(flag, command)
            script = game / next(c.split("=", 1)[1] for c in command if c.startswith("-PlaytestScript="))
            plan = motion_pass.read(script)
            stem = plan["id"]
            self.assertEqual(script, game / f"Saved/Crossings/{stem}.json")
            self.assertIn(f"-PlaytestRunId={stem}", command)
            out = game / "Saved/PlaytestCaptures"
            (out / f"{stem}_frames").mkdir(parents=True)
            for item in plan["evidence"]:
                (out / item).write_bytes(b"{}")
            log.write_text(f"Bringing World {package.MAP}.L_ShuangjinCrossings\nPlaytest script finished: PASS")
            return 0

        args = ["--packaged", "--routes", "hall", "--preset", "low", "--async-png"]
        with patch.multiple(motion_pass.capture, ROOT=self.root, SHOTS=package.SHOTS), \
                patch.object(package, "Lock"), patch.object(package, "run_logged", side_effect=record), \
                patch.object(motion_pass.shutil, "disk_usage", return_value=SimpleNamespace(free=2**40)), \
                patch.object(motion_pass, "verify", return_value=[]) as verify:
            self.assertEqual(motion_pass.main(args), 0)
            folder, plan, preset = verify.call_args.args
            self.assertEqual(verify.call_args.kwargs, {"packaged": True, "hall": True})
            self.assertEqual(preset, "low")
            self.assertEqual(folder.parent, package.SHOTS / "motion/packaged")
            self.assertEqual(motion_pass.read(folder / "script.json"), plan)
            self.assertEqual(motion_pass.read(folder / "session.json")["build"], receipt)
            self.assertTrue((folder / f"{plan['id']}_frames").is_dir())
            self.assertTrue((folder / "manifest.json").is_file())
            with patch.object(package, "verify", side_effect=[receipt, dict(receipt, commit="b" * 40)]), \
                    contextlib.redirect_stderr(io.StringIO()) as failed:
                self.assertEqual(motion_pass.main(args), 1)
            self.assertIn("package changed", failed.getvalue())
            verify.assert_called_once()


if __name__ == "__main__":
    unittest.main()
