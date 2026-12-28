"""Regression tests for the round.py still recovery tool. No Unreal launch."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import recover

capture = recover.capture


class CityInputsTests(unittest.TestCase):
    def test_hashes_runtime_bytes_and_names_without_generated_config_or_checkout_noise(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(capture, "ROOT", Path(tmp)):
            root = Path(tmp)
            sources = ("Content/Shuangjin/Textures/T_SJ_Shelter.uasset", "Content/Core/M_Weather.uasset",
                       "Content/Shuangjin/Meshes/Bridges/SM_Deck.uasset", "Content/Data/Crossings/ShuangjinDoors.json",
                       "Config/DefaultScalability.ini", "TheWindsOfMurim.uproject")
            for name in (*sources, "Content/Maps/L_ShuangjinCrossings.umap", "Content/Data/Crossings/Atmosphere.json"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"original\n")
            config = root / "Config/DefaultEngine.ini"
            config.write_bytes(b"[Section]\nKey=1\n")
            baseline = capture.city_inputs()
            self.assertEqual(baseline["mapSha256"], capture.digest(root / "Content/Maps/L_ShuangjinCrossings.umap"))
            config.write_bytes(b"[Section]\r\nKey=1\r\n\r\n"
                               b"[/Script/AndroidFileServerEditor.Settings]\r\nEnabled=True\r\n")
            with patch.object(capture, "git", return_value=""):
                self.assertEqual(baseline["cityInputsSha256"], capture.build_facts()["cityInputsSha256"])
            for name in sources:
                with self.subTest(name=name):
                    path = root / name
                    path.write_bytes(b"modified\n")
                    changed = capture.city_inputs()
                    self.assertEqual(changed["mapSha256"], baseline["mapSha256"])
                    self.assertNotEqual(changed["cityInputsSha256"], baseline["cityInputsSha256"])
                    path.write_bytes(b"original\n")
            asset = (root / sources[0]).rename(root / "Content/Shuangjin/Textures/New.uasset")
            self.assertNotEqual(baseline, capture.city_inputs())
            asset.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "LFS pointer"):
                capture.city_inputs()


class BuildIdentityTests(unittest.TestCase):
    def test_every_game_module_is_part_of_the_build(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(capture, "ROOT", Path(tmp)), \
                patch.object(capture, "git", return_value=""), patch.object(capture, "city_inputs", return_value={}):
            folder = Path(tmp) / "Binaries/Win64"
            folder.mkdir(parents=True)
            names = {m: f"UnrealEditor-{m}.dll" for m in ("MurimCore", "MurimGame", "MurimEditor")}
            for name in names.values():
                (folder / name).write_bytes(b"first")
            (folder / "UnrealEditor.modules").write_text(json.dumps({"BuildId": "1", "Modules": names}))
            before = capture.build_facts()["gameModuleSha256"]
            self.assertRegex(before, "^[0-9a-f]{64}$")
            for name in names.values():
                with self.subTest(name):
                    (folder / name).write_bytes(b"second")
                    self.assertNotEqual(capture.build_facts()["gameModuleSha256"], before)
                    (folder / name).write_bytes(b"first")
                    self.assertEqual(capture.build_facts()["gameModuleSha256"], before)
            (folder / names["MurimCore"]).unlink()
            self.assertEqual(capture.build_facts()["gameModuleSha256"], "")


class ControlTests(unittest.TestCase):
    def test_a_control_the_game_did_not_apply_is_rejected(self):
        plain = dict(scaleFigure=False, directionalLights=True, rainHidden=False, snowHidden=False, bloom=True, fog=True)
        for condition, flag, applied in (("noon-figure", "scaleFigure", True), ("noon-nosun", "directionalLights", False),
                                         ("rain-nostreaks", "rainHidden", True), ("snow-nostreaks", "snowHidden", True)):
            with self.subTest(condition):
                capture.check_diagnostics({"overrides": dict(plain, **{flag: applied})}, condition, [], {})
                for flags in (plain, {k: v for k, v in plain.items() if k != flag}):
                    with self.assertRaisesRegex(ValueError, flag):
                        capture.check_diagnostics({"overrides": flags}, condition, [], {})
                # A control left on from an earlier shot spoils the plain picture too.
                with self.assertRaisesRegex(ValueError, flag):
                    capture.check_diagnostics({"overrides": dict(plain, **{flag: applied})}, condition.split("-")[0], [], {})


class ClipTests(unittest.TestCase):
    """The short films. A failed script, a missing receipt or a short clip is a failure and keeps its frames."""

    def film(self, verdict="Playtest script finished: PASS", code=0, frames=120, listed=None, receipt=True,
             completed=True, name="rain-street"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def launch(args, log, env, success=""):
                path = root / "Saved/Crossings/logs" / log
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(verdict + "\n")
                raw = root / f"hook/XC-{name}_frames"
                raw.mkdir(parents=True)
                for i in range(frames):
                    (raw / f"frame_{i:06d}.png").write_bytes(b"png")
                count = frames if listed is None else listed
                if receipt:
                    capture.write(root / f"hook/XC-{name}.clip.json", dict(clipStem=f"XC-{name}", fps=30, frameCount=count,
                                  frames=[dict(frameIndex=i) for i in range(count)]))
                capture.write(root / f"hook/XC-{name}.route.json", dict(completed=completed, sampleCount=frames - 1))
                return code or int(bool(success) and success not in verdict)

            with patch.multiple(capture, ROOT=root, HOOK_OUT=root / "hook", SHOTS=root / "shots", launch=launch,
                                sheet=lambda *a, **k: None, is_black=lambda p: False), \
                    patch.object(capture.subprocess, "run"), patch("builtins.print"):
                result = capture.motion([name])
            return result, len(list((root / f"hook/XC-{name}_frames").glob("*.png")))

    def test_a_complete_film_passes(self):
        self.assertEqual(self.film()[0], 0)
        self.assertEqual(self.film(name="pan-noon")[0], 0)

    def test_failed_script_short_or_unlisted_film_fails_and_keeps_the_frames(self):
        for change in (dict(verdict="Playtest script finished: FAIL", frames=3), dict(verdict="no verdict"),
                       dict(frames=3), dict(listed=119), dict(receipt=False), dict(code=3),
                       dict(name="pan-noon", completed=False), dict(name="pan-noon", frames=capture.MAX_CLIP_FRAMES)):
            with self.subTest(change):
                result, kept = self.film(**change)
                self.assertNotEqual(result, 0)
                self.assertEqual(kept, change.get("frames", 120))


class ResumeTests(unittest.TestCase):
    def run_resume(self, ready, codes, stale="", dirty=False, taken_dirty=False):
        from tools.shuangjin.engine import audit_evidence as audit
        views = [f"v{i}" for i in range(100)]
        launches = []

        def take(some, conditions, preset, extra):
            launches.append((preset, conditions[0], len(some)))
            return codes.pop(0) if codes else 0

        def inspect(source, build, method, preset, view, condition, extra):
            return {"status": "READY", "dirtyAtCapture": taken_dirty} if (preset, condition, view) in ready else {
                "status": "BLOCKED"}

        with patch.object(capture, "capture", side_effect=take), patch.object(audit, "inspect", side_effect=inspect), \
                patch.object(capture, "build_facts", return_value=dict(dict.fromkeys(audit.BUILD_KEYS, "x"), dirty=dirty)), \
                patch.object(capture.compiled, "stale", return_value=stale), patch("builtins.print"):
            return capture.resume(views, ["dawn", "noon"], ["epic", "low"], []), launches

    def test_only_missing_frames_are_taken_in_short_launches(self):
        ready = {("epic", "dawn", f"v{i}") for i in range(100)} | {("epic", "noon", f"v{i}") for i in range(50)}
        code, launches = self.run_resume(ready, [])
        self.assertEqual(code, 0)
        self.assertEqual(launches, [("epic", "noon", 45), ("epic", "noon", 5), ("low", "dawn", 45), ("low", "dawn", 45),
                                    ("low", "dawn", 10), ("low", "noon", 45), ("low", "noon", 45), ("low", "noon", 10)])

    def test_a_stale_build_is_refused_even_when_every_frame_is_there(self):
        """No game starts then, so the check in run.launch is never reached."""
        everything = {(p, c, f"v{i}") for p in ("epic", "low") for c in ("dawn", "noon") for i in range(100)}
        self.assertEqual(self.run_resume(everything, []), (0, []))
        self.assertEqual(self.run_resume(everything, [], stale="Source changed"), (1, []))

    def test_a_clean_build_takes_frames_of_a_changed_tree_again(self):
        everything = {(p, c, f"v{i}") for p in ("epic", "low") for c in ("dawn", "noon") for i in range(100)}
        code, launches = self.run_resume(everything, [], taken_dirty=True)
        self.assertEqual((code, sum(n for *_, n in launches)), (0, 400))
        self.assertEqual(self.run_resume(everything, [], taken_dirty=True, dirty=True), (0, []))  # a trial can go on

    def test_untracked_source_makes_a_build_dirty(self):
        for answers, dirty in ((("", ""), False), ((" M x", ""), True), (("", "?? Source/New.cpp"), True)):
            def git(*args):
                return "c" * 40 if args[0] == "rev-parse" else answers["Source" in args]

            with patch.object(capture, "git", side_effect=git), patch.object(capture, "game_modules", return_value="m"), \
                    patch.object(capture, "city_inputs", return_value={}), patch.object(capture, "strip_editor_litter"):
                self.assertIs(capture.build_facts()["dirty"], dirty)

    def test_a_failed_launch_stops_the_run(self):
        code, launches = self.run_resume(set(), [0, 1])
        self.assertEqual((code, len(launches)), (1, 2))

    def test_unknown_build_takes_nothing(self):
        with patch.object(capture, "build_facts", return_value={"commit": "x"}), patch.object(capture, "capture") as take, \
                patch("builtins.print"):
            self.assertEqual(capture.resume(["v"], ["noon"], ["low"], []), 1)
        take.assert_not_called()


class RoundTests(unittest.TestCase):
    def test_new_steps_run_only_by_name_and_keep_the_default_round(self):
        import sys

        from tools.shuangjin.engine import round as sweep
        before = ("build", "tests", "traversal", "form", "air", "return", "shadows", "lamps", "landings", "stairs", "shelter",
                  "epic", "snow", "evidence", "low", "presets", "weather", "motion")
        self.assertEqual(tuple(sweep.STEPS), before)
        self.assertEqual(set(sweep.EXTRA), {"stills", "returns", "shops", "craft", "port", "water", "loaded"})
        for name in sweep.EXTRA:
            ran = []
            with patch.object(sys, "argv", ["round.py", "--only", name]), patch("builtins.print"), \
                    patch.object(sweep.subprocess, "run", side_effect=lambda c, **k: ran.append(c[1:]) or type("R", (), {"returncode": 0})):
                self.assertEqual(sweep.main(), 0)
            self.assertTrue(all((capture.ROOT / c[0]).is_file() for c in ran), name)
            self.assertEqual(sum("audit_evidence.py" in c[0] for c in ran), int(name in sweep.SETS), name)
            for command in ran:
                if "--views" in command:
                    self.assertTrue(capture.select(command[command.index("--views") + 1]))
        self.assertEqual(len(capture.select(sweep.SETS["stills"][0])) * len(sweep.SETS["stills"][1].split(",")) * 2, 720)
        for flags, wanted in (([], False), (["--diagnostic"], True)):
            ran = []
            with patch.object(sys, "argv", ["round.py", "--only", "stills,lamps", *flags]), patch("builtins.print"), \
                    patch.object(sweep.subprocess, "run", side_effect=lambda c, **k: ran.append(c[1:]) or type("R", (), {"returncode": 0})):
                self.assertEqual(sweep.main(), 0)
            self.assertEqual({("audit_evidence.py" in c[0], "--diagnostic" in c) for c in ran}, {(True, wanted), (False, False)})
        with patch.object(sys, "argv", ["round.py", "--only", "stils"]), patch("sys.stderr"), self.assertRaises(SystemExit):
            sweep.main()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name)
        self.view = "SJ-01-landing"
        views = patch.object(capture, "VIEWS", {self.view: capture.VIEWS[self.view]})
        views.start()
        self.addCleanup(views.stop)
        scripts = self.source / "scripts"
        scripts.mkdir()
        paths = []
        for i, condition in enumerate(capture.CHECKS.values()):
            path = scripts / f"run_{i}.json"
            capture.write(path, capture.script(f"XC-run-{i}", [self.view], [condition], "epic"))
            paths.append(f"Saved/Crossings/scripts/{path.name}")
        capture.write(scripts / "batch.json", {"schemaVersion": 1, "scripts": paths})
        self.run_id = "d" * 32
        (self.source / "capture-epic.log").write_text(
            f"LogInit: Command Line: {capture.MAP} -game -PlaytestBatch=Saved/Crossings/scripts/batch.json "
            "-ForceSeed=20260101 -MurimPlaytestIni=Saved/Playtest/crossings_epic.ini -RenderOffscreen "
            "-Windowed -ResX=2560 -ResY=1440 -ForceRes -nosound -unattended -usefixedtimestep "
            f"-fps=30 -Deterministic -devlog -stdout -FullStdOutLogOutput -PlaytestRunId={self.run_id}\n"
            f"Load map complete {capture.MAP}\n")
        self.png = self.source / "raw" / capture.shot_name(self.view, "dawn", "epic")
        self.png.parent.mkdir()
        Image.new("RGB", (2560, 1440), "grey").save(self.png)
        x, y, z, yaw, pitch = capture.pose(self.view)
        self.meta = self.png.with_suffix(".meta.json")
        self.game = {
            "schemaVersion": 1, "checkId": "XC-run-0", "filename": self.png.name, "lensBlocked": False,
            "runId": self.run_id, "frameId": 150, "seed": "20260101", "packaged": False,
            "captureMethod": "offscreenViewport", "renderScalePct": 100, "scalabilityLevel": 3,
            "effectivePreset": "Epic", "graphicsQualityPreset": "Epic", "screenPercentageActual": 100,
            "activeUpscalerRenderer": "TSR", "expectedWidth": 2560, "expectedHeight": 1440,
            "observedViewportWidth": 2560, "observedViewportHeight": 1440,
            "observedBackbufferWidth": 2560, "observedBackbufferHeight": 1440,
            "cameraPose": {"eyeXCm": x, "eyeYCm": y, "eyeZCm": z, "pitchDeg": pitch, "yawDeg": yaw % 360,
                           "fovDeg": 75},
            "clock": {"year": 1, "season": 0, "day": 3, "tickInDay": 13060},
            "weather": {"state": "Clear", "rain": 0, "snow": 0, "blendAlpha": 1},
            "wetness": 0, "puddle": 0, "sunSimDeg": 15, "sunRenderedDeg": 15, "sunLux": 7, "ev100": -3,
        }
        capture.write(self.meta, self.game)

    def test_missing_snapshot_never_backfills_current_build_or_overwrites(self):
        output = self.source / "separate"
        with patch.object(capture, "build_facts", side_effect=AssertionError):
            result = recover.audit(self.source, "epic", output)
        self.assertIsNone(result["build"])
        self.assertTrue(result["diagnosticOnly"])
        self.assertEqual(len(result["missing"]), 3)
        self.assertEqual(list(result["pairs"]), [self.png.name])
        for path in (self.png, self.meta):
            self.assertEqual(path.read_bytes(), (output / path.name).read_bytes())
        with self.assertRaises(FileExistsError):
            recover.audit(self.source, "epic", output)

    def test_default_layout_reads_hook_folder_and_nested_log(self):
        live = self.source / "Saved" / "Crossings"
        (live / "logs").mkdir(parents=True)
        (self.source / "scripts").rename(live / "scripts")
        (self.source / "capture-epic.log").rename(live / "logs" / "capture-epic.log")
        with patch.multiple(capture, ROOT=self.source, HOOK_OUT=self.png.parent):
            self.assertIn(self.png.name, recover.audit(None, "epic")["pairs"])

    def test_capture_binds_hook_result_to_fresh_launch(self):
        image = self.png.read_bytes()
        ids = []

        def launch(args, log, env, success):
            self.assertEqual(success, "Playtest script finished: PASS")
            output = self.source / "Saved/Crossings/logs" / log
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
            arg = args[args.index("-FullStdOutLogOutput") + 1]
            self.assertRegex(arg, r"^-PlaytestRunId=[a-f0-9]{32}$")
            ids.append(arg.split("=")[1])
            self.png.write_bytes(image)
            # The next invocation gets a stale sidecar from the first.
            capture.write(self.meta, dict(self.game, runId=ids[0]))
            return 0

        with patch.multiple(capture, ROOT=self.source, HOOK_OUT=self.png.parent, SHOTS=self.source / "shots",
                            launch=launch, build_facts=lambda: {}, sheet=lambda *args: None):
            self.assertEqual(capture.capture([self.view], ["dawn"], "epic", []), 0)
            self.assertNotEqual(capture.capture([self.view], ["dawn"], "epic", []), 0)
        self.assertNotEqual(*ids)
        self.assertTrue(self.png.exists())

    def test_mismatched_or_stale_sidecar_and_broken_png(self):
        for key, wrong in (("runId", "other"), ("captureMethod", "playerViewport"), ("packaged", True),
                           ("checkId", "XC-run-2"), ("effectivePreset", "Low"), ("observedBackbufferWidth", 1920),
                           ("filename", "other.png"), ("clock", dict(self.game["clock"], tickInDay=21610)),
                           ("weather", dict(self.game["weather"], state="Rain")),
                           ("cameraPose", dict(self.game["cameraPose"], yawDeg=1))):
            with self.subTest(key=key):
                capture.write(self.meta, dict(self.game, **{key: wrong}))
                self.assertIn(self.png.name, recover.audit(self.source, "epic")["rejected"])
        capture.write(self.meta, self.game)
        os.utime(self.meta, (1, 1))
        self.assertIn(self.png.name, recover.audit(self.source, "epic")["rejected"])
        capture.write(self.meta, self.game)
        self.png.write_bytes(self.png.read_bytes()[:100])
        self.assertIn(self.png.name, recover.audit(self.source, "epic")["rejected"])

    def test_changed_build_or_script_blocks_batch(self):
        snapshot = self.source / "build.json"
        build = dict(commit="a" * 40, gameModuleSha256="b" * 64, mapSha256="c" * 64, atmosphereSha256="d" * 64,
                     cityInputsSha256="e" * 64)
        recover.write_new(snapshot, build)
        started = (self.source / "scripts/batch.json").stat().st_mtime_ns
        os.utime(snapshot, ns=(started, started))
        inspected = patch.object(capture, "map_is_inspected", return_value=True)
        with inspected, patch.object(capture, "build_facts") as facts:
            facts.return_value = build
            result = recover.audit(self.source, "epic")
            self.assertEqual(result["build"], build)
            self.assertFalse(result["diagnosticOnly"])
            legacy = build.copy()
            del legacy["cityInputsSha256"]
            capture.write(snapshot, legacy)
            os.utime(snapshot, ns=(started, started))
            older = recover.audit(self.source, "epic")
            self.assertTrue(older["diagnosticOnly"])
            self.assertEqual(older["build"], legacy)
            capture.write(snapshot, build)
            os.utime(snapshot, ns=(started, started))
            log = self.source / "capture-epic.log"
            original = log.read_text()
            log.write_text(original.replace(f" -PlaytestRunId={self.run_id}", ""))
            self.assertTrue(recover.audit(self.source, "epic")["diagnosticOnly"])
            log.write_text(original)
            with patch.object(recover, "BASE_VIEWS", (self.view,)), patch.dict(
                    capture.VIEWS, {"SJ-01-crown": ()}):
                self.assertTrue(recover.audit(self.source, "epic")["diagnosticOnly"])
                changed = self.source / "scripts/run_3.json"
                capture.write(changed, capture.script("XC-run-3", list(capture.VIEWS), ["night"], "epic"))
                with self.assertRaisesRegex(ValueError, "run_3"):
                    recover.audit(self.source, "epic")
            capture.write(changed, capture.script("XC-run-3", [self.view], ["night"], "epic"))
            for key in build:
                facts.return_value = dict(build, **{key: "f" * 64})
                with self.assertRaisesRegex(ValueError, "build"):
                    recover.audit(self.source, "epic")
            facts.return_value = build
            os.utime(snapshot, (1, 1))
            with self.assertRaisesRegex(ValueError, "build"):
                recover.audit(self.source, "epic")
        path = self.source / "scripts/run_0.json"
        script = json.loads(path.read_text())
        script["steps"][5]["tickInDay"] += 1
        capture.write(path, script)
        with self.assertRaisesRegex(ValueError, "run_0"):
            recover.audit(self.source, "epic")

    def test_weather_controls_preserve_the_underlying_condition(self):
        for condition, state, rain, snow in (("rain-nohaze", "Rain", 1, 0), ("snow", "Snow", 0, 1),
                                            ("mist", "OvercastMist", 0, 0)):
            with self.subTest(condition=condition):
                hour, season, day, _ = capture.CONDITIONS[condition.partition("-")[0]]
                clock = dict(year=1, season=season, day=day, tickInDay=round(hour * capture.TICKS_PER_HOUR) + 8)
                sky = dict(state=state, rain=rain, snow=snow, blendAlpha=1)
                game = dict(self.game, clock=clock, weather=sky)
                args = (self.png, game, "XC-run-0", self.view, condition, "Epic", 2560, 1440)
                self.assertEqual(recover.check_still(*args).size, (2560, 1440))
                sky["state"] = "Clear"
                with self.assertRaisesRegex(ValueError, "weather"):
                    recover.check_still(*args)

    def test_check_batch_accepts_nosplash_and_rejects_unexpected_flags(self):
        log = self.source / "capture-epic.log"
        original = log.read_text()
        with_flags = original.replace("-RenderOffscreen -Windowed", "-RenderOffscreen -MurimNoCursorWarp -Windowed")
        with_flags = with_flags.replace("-nosound -unattended", "-nosound -nosplash -unattended")
        self.assertNotEqual(with_flags, original)
        log.write_text(with_flags)
        views, _, _, run_id = recover.check_batch(self.source, "epic")
        self.assertEqual(views, (self.view,))
        self.assertEqual(run_id, self.run_id)
        log.write_text(with_flags.replace("-nosplash", "-unexpectedflag"))
        with self.assertRaisesRegex(ValueError, "unexpected launch arguments"):
            recover.check_batch(self.source, "epic")


if __name__ == "__main__":
    unittest.main()
