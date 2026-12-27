"""Exercise the still audit with native-size synthetic PNGs in a temporary directory."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import audit_evidence as audit
from tools.shuangjin.engine.presets import OCCLUSION


class WeatherRegisterTest(unittest.TestCase):
    def test_each_phase_can_be_captured_under_all_four_skies(self):
        c = audit.capture
        seasons = [c.SPRING, c.AUTUMN, c.SPRING, c.WINTER]
        for tick, group in ((13050, ("dawn", "mistdawn", "raindawn", "snowdawn")),
                            (21600, ("noon", "mistnoon", "rainnoon", "snow")),
                            (33300, ("evening", "mistevening", "rain", "snowevening")),
                            (40500, ("night", "mistnight", "rainnight", "snownight"))):
            for weather, condition in enumerate(group):
                with self.subTest(condition=condition):
                    steps = c.steps_for(["SJ-03-centre"], condition, "low")
                    clocks = [s for s in steps if s["op"] == "force_clock"]
                    self.assertEqual({(s["season"], s["day"], s["tickInDay"]) for s in clocks},
                                     {(seasons[weather], 3, tick)})
                    self.assertEqual([s["speed"] for s in steps if s["op"] == "force_weather"], [weather])
        self.assertEqual(c.CONDITIONS["mist"], (9., c.AUTUMN, 3, c.MIST))
        self.assertEqual(c.CONDITIONS["dusk"], (18., c.AUTUMN, 3, c.CLEAR))


class StillAuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name)
        self.build = dict(commit="a" * 40, dirty=False, mapSha256="b" * 64, atmosphereSha256="c" * 64,
                          gameModuleSha256="d" * 64, cityInputsSha256="f" * 64)
        self.view = "SJ-01-crown"
        self.png = self.pair()

    def pair(self, preset="low", view=None, packaged=False):
        view = view or self.view
        folder = ("packaged-viewport-" if packaged else "") + preset
        path = self.source / folder / f"{view}__rain.png"
        path.parent.mkdir(exist_ok=True)
        label, w, h = audit.capture.PRESETS[preset]
        image = Image.new("RGB", (w, h), "navy")
        image.paste("gray", (0, 0, w // 2, h))
        image.save(path)
        x, y, z, yaw, pitch = audit.capture.pose(view)
        camera = dict(eyeXCm=x, eyeYCm=y, eyeZCm=z, yawDeg=yaw, pitchDeg=pitch, fovDeg=75,
                      eyePitchDeg=pitch, eyeYawDeg=yaw - 360, eyeRollDeg=0)
        actor = dict(kind="ghostCamera", xCm=x, yCm=y, zCm=z, yawDeg=yaw, pitchDeg=pitch, rollDeg=0)
        clock = dict(year=1, season=0, day=3, tickInDay=33310, paused=False)
        weather = dict(state="Rain", currentState="Rain", targetState="Rain", rain=1, snow=0, mist=.35, blendAlpha=1,
                       windStrength=.5, windGustStrength=.4, morningMistWeight=0, windX=0, windY=1, windTime=3,
                       blendTicks=0, holdTicksRemaining=400)
        history = [dict(frameId=12, currentState="Rain", targetState="Rain", forcedWeather=True,
                        tickInDay=33300, simWetness=0, simPuddle=0)]
        overrides = dict(forcedWeather=True, fog=True, bloom=True, scaleFigure=False, pointLights=True, spotLights=True,
                         lampEmissionWeight=.5, lampSpillWeight=.5, hallLampIntensity=31.2, hallLampVisible=True,
                         directionalLights=True, engineMessages=False, rainHidden=False)
        light = dict(method=1, minBrightness=-2, maxBrightness=4, bias=0, exposure=8, luminanceMax=1, enabled=True)
        observed = dict(clock=clock, weather=weather, lensBlocked=False, sunSimDeg=-6, sunRenderedDeg=7, sunLux=.2,
                        wetness=1, puddle=1, ev100=-3)
        game = dict(schemaVersion=1, filename=f"XC-{preset}-{path.name}", frameId=55, packaged=packaged, runId="test",
                    checkId="XC-packaged-rain" if packaged else "XC-run-0",
                    captureMethod="playerViewport" if packaged else "offscreenViewport", seed="20260101",
                    graphicsQualityPreset=label, effectivePreset=label, scalabilityLevel=3 if preset == "epic" else 0,
                    activeUpscalerRenderer="TSR", screenPercentageActual=100, renderScalePct=100, expectedWidth=w, expectedHeight=h,
                    observedViewportWidth=w, observedViewportHeight=h, observedBackbufferWidth=w, observedBackbufferHeight=h,
                    cameraPose=camera, actorPose=actor, shoulderDistanceCm=None, nearPlaneHitDistanceCm=400,
                    occlusion=dict(zip(audit.OCCLUSION_KEYS, OCCLUSION[label])),
                    weatherHistory=history, weatherHistoryTruncated=False, lampWeight=.5, sunSimDirection=[.99452, 0, -.10453],
                    sunRenderedDirection=[0, .99255, .12187], adaptation=light, overrides=overrides,
                    openDoors=[dict(id=i, open=1, moving=False) for i in audit.capture.DOOR_IDS.get(view, ())], **observed)
        build = self.build.copy()
        if packaged:
            build.update(packaged=True, packageSha256="e" * 64)
        raw = path.with_suffix(".meta.json")
        raw.write_text(json.dumps(game), encoding="utf-8")
        audit.capture.record(path, raw, view, "rain", preset, build)
        return path

    def report(self, presets=("low",), views=None):
        return audit.audit(self.source, self.build, "editor-offscreen", presets, views or [self.view], ["rain"])

    def test_two_native_frames_do_not_sign_off_art(self):
        self.pair("epic")
        result = self.report(("epic", "low"))
        self.assertEqual(result["counts"], {"READY": 2})
        for row in result["shots"]:
            self.assertIsNone(row["artVerdict"])
            self.assertEqual(row["frameId"], 55)
            self.assertEqual(row["metaSha256"], audit.capture.digest((self.source / row["file"]).with_suffix(".json")))

    def test_a_view_named_for_an_open_door_needs_that_door_open_in_its_own_frame(self):
        view = "SJ-04-open-court"
        path = self.pair(view=view).with_suffix(".json")
        self.assertEqual(self.report(views=[view])["counts"], {"READY": 1})
        original = json.loads(path.read_text(encoding="utf-8"))
        both = original["game"]["openDoors"]
        self.assertEqual([d["id"] for d in both], ["D4-02_Door_01", "D4-02_Door_02"])
        extra = dict(id="D2-12_Door_01", open=1, moving=False)
        for doors, status in (([], "FAIL"), (both[:1], "FAIL"), ([both[0], dict(both[1], open=.4)], "FAIL"),
                              ([both[0], dict(both[1], moving=True)], "FAIL"), ([*both, extra], "FAIL"),
                              (None, "BLOCKED"), ([{"id": 3}], "BLOCKED")):
            with self.subTest(doors=doors):
                path.write_text(json.dumps(dict(original, game=dict(original["game"], openDoors=doors))))
                self.assertEqual(self.report(views=[view])["counts"], {status: 1})
        game = {k: v for k, v in original["game"].items() if k != "openDoors"}  # every frame taken before this check
        path.write_text(json.dumps(dict(original, game=game)))
        row, = self.report(views=[view])["shots"]
        self.assertEqual((row["status"], row["reason"]), ("BLOCKED", "missing openDoors"))

    def test_a_frame_of_an_uncommitted_build_is_diagnostic_and_never_ready(self):
        self.assertEqual(self.report()["evidence"], "committed build")
        side = self.png.with_suffix(".json")
        data = json.loads(side.read_text(encoding="utf-8"))
        data["build"]["dirty"] = True
        side.write_text(json.dumps(data), encoding="utf-8")
        result = self.report()
        self.assertEqual((result["counts"], result["evidence"]), ({"DIAGNOSTIC": 1}, "not release evidence"))
        self.assertIn("uncommitted", result["shots"][0]["reason"])
        manifest = self.source / "build.json"
        manifest.write_text(json.dumps(self.build), encoding="utf-8")
        command = ["--build-manifest", str(manifest), "--source", str(self.source), "--views", self.view,
                   "--conditions", "rain", "--preset", "low"]
        for extra, code in (([], 2), (["--diagnostic"], 0)):
            with contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(audit.main([*command, *extra]), code)
            self.assertIn("DIAGNOSTIC stills, not release evidence", said.getvalue())
            self.assertNotIn("READY", out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["evidence"], "diagnostic")

    def test_the_audit_asks_whether_the_modules_match_the_source(self):
        """Source built and captured, then restored: commit, map and modules all match, but no commit holds the build."""
        command = ["--source", str(self.source), "--views", self.view, "--conditions", "rain", "--preset", "low"]
        with patch.object(audit, "stale", return_value="Source changed since the editor modules were compiled"), \
                patch.object(audit.capture, "build_facts", return_value=self.build), \
                contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as stop:
                audit.main(command)
            self.assertNotEqual(stop.exception.code, 0)
            self.assertIn("Source changed", said.getvalue())
            manifest = self.source / "build.json"  # a build named on purpose is judged by itself
            manifest.write_text(json.dumps(self.build), encoding="utf-8")
            self.assertEqual(audit.main([*command, "--build-manifest", str(manifest)]), 0)
        with patch.object(audit, "stale", return_value="") as asked, \
                patch.object(audit.capture, "build_facts", return_value=self.build), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main(command), 0)
        asked.assert_called_once_with(audit.capture.ROOT)

    def test_a_frame_with_the_wrong_city_settings_is_no_evidence(self):
        side = self.png.with_suffix(".json")
        data = json.loads(side.read_text(encoding="utf-8"))
        self.assertEqual(self.report()["shots"][0]["status"], "READY")
        for key, value, status in (("r.LightMaxDrawDistanceScale", .55, "FAIL"), ("r.AOQuality", 2, "FAIL"),
                                   ("r.Shadow.Virtual.ResolutionLodBiasLocal", 2., "FAIL"),
                                   ("r.LightMaxDrawDistanceScale", None, "BLOCKED")):
            with self.subTest(key=key, value=value):
                changed = json.loads(json.dumps(data))
                changed["game"]["occlusion"][key] = value
                if value is None:
                    del changed["game"]["occlusion"][key]
                side.write_text(json.dumps(changed), encoding="utf-8")
                row = self.report()["shots"][0]
                self.assertEqual(row["status"], status)
                self.assertIn(key, row["reason"])

    def test_weather_that_turned_during_the_run_is_rejected(self):
        path = self.png.with_suffix(".json")
        original = json.loads(path.read_text(encoding="utf-8"))
        for change in (dict(state="Clear"), dict(currentState="Clear"), dict(targetState="Clear"), dict(blendAlpha=.02),
                       dict(rain=.98), dict(rain=0), dict(snow=.01)):
            with self.subTest(change=change):
                weather = dict(original["weather"], **change)
                game = dict(original["game"], weather=weather)
                last = dict(game["weatherHistory"][-1], **{k: v for k, v in change.items() if k.endswith("State")})
                game["weatherHistory"] = [*game["weatherHistory"][:-1], last]
                path.write_text(json.dumps(dict(original, weather=weather, game=game)), encoding="utf-8")
                self.assertEqual(self.report()["counts"], {"FAIL": 1})

    def test_absences_are_counted_even_if_directory_is_empty(self):
        self.png.unlink()
        self.assertEqual(self.report(("epic", "low"))["counts"], {"BLOCKED": 2})

    def test_wrong_size_and_uniform_pixels_fail_even_when_report_claims_success(self):
        for size, reason in [((2560, 1440), "wrong native resolution"), ((1920, 1080), "uniform frame")]:
            Image.new("RGB", size).save(self.png)
            row = self.report()["shots"][0]
            self.assertEqual((row["status"], row["reason"]), ("FAIL", reason))

    def test_corrupt_file_missing_or_invalid_metadata_blocks(self):
        sidecar = self.png.with_suffix(".json")
        sidecar.unlink()
        self.assertEqual(self.report()["counts"], {"BLOCKED": 1})
        for invalid in ("{", '{"game":{}, "game":{}}', "null"):
            sidecar.write_text(invalid, encoding="utf-8")
            self.assertEqual(self.report()["counts"], {"BLOCKED": 1})
        self.png.write_bytes(self.png.read_bytes()[:-20])
        self.assertEqual(self.report()["counts"], {"BLOCKED": 1})

    def test_stale_and_fabricated_sidecars_are_blocked_separately_from_observed_failures(self):
        path = self.png.with_suffix(".json")
        original = path.read_text(encoding="utf-8")
        cases = [("sha256", "0" * 64), ("build.mapSha256", "0" * 64), ("build.cityInputsSha256", "0" * 64),
                 ("game.frameId", True),
                 ("game.weatherHistory", []), ("game.adaptation.bias", float("nan")),
                 ("game.captureMethod", "sceneCapture"), ("game.sunSimDirection", [0, 0, 0]),
                 ("game.lampWeight", None), ("game.filename", "old.png"), ("game", None),
                 ("game.sunSimDirection", [0, 1, 0]), ("game.adaptation.luminanceMax", 1.2)]
        failures = [("game.cameraPose.eyeYawDeg", 2), ("game.scalabilityLevel", -1), ("game.nearPlaneHitDistanceCm", 12),
                    ("game.screenPercentageActual", 75), ("game.observedViewportWidth", 960), ("game.overrides.fog", False),
                    ("game.effectivePreset", "Epic"), ("game.weather.rain", 0), ("game.clock.tickInDay", 21608),
                    ("game.lampWeight", 0), ("game.renderScalePct", 75)]
        for status, changes in [("BLOCKED", cases), ("FAIL", failures)]:
            for key, value in changes:
                with self.subTest(key=key):
                    data = json.loads(original)
                    obj = data
                    *parts, leaf = key.split(".")
                    for part in parts:
                        obj = obj[part]
                    obj[leaf] = value
                    if data["game"]:
                        data.update(weather=data["game"]["weather"], clock=data["game"]["clock"])
                    data["verdict"] = "PASS"
                    path.write_text(json.dumps(data), encoding="utf-8")
                    self.assertEqual(self.report()["counts"], {status: 1})

    def test_identical_png_at_two_registered_poses_blocks_both(self):
        self.pair(view="SJ-01-landing")
        self.assertEqual(self.report(views=[self.view, "SJ-01-landing"])["counts"], {"BLOCKED": 2})

    def test_old_build_cannot_identify_current_city_assets(self):
        path = self.png.with_suffix(".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["build"]["cityInputsSha256"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.report()["counts"], {"BLOCKED": 1})
        del self.build["cityInputsSha256"]
        with self.assertRaisesRegex(ValueError, "cityInputsSha256"):
            self.report()

    def test_nostreaks_control_needs_hidden_sprites_and_continued_rain(self):
        data = json.loads(self.png.with_suffix(".json").read_text(encoding="utf-8"))
        frame = self.png.with_name(f"{self.view}__rain-nostreaks.png")
        self.png.rename(frame)
        data.update(file=frame.name, control="nostreaks")
        data["game"]["filename"] = f"XC-low-{frame.name}"
        for hidden, expected in ((False, "FAIL"), (True, "READY")):
            data["game"]["overrides"]["rainHidden"] = hidden
            frame.with_suffix(".json").write_text(json.dumps(data), encoding="utf-8")
            result = audit.audit(self.source, self.build, "editor-offscreen", ["low"], [self.view], ["rain-nostreaks"])
            self.assertEqual(result["counts"], {expected: 1})

    def test_natural_weather_and_forced_setup_are_distinct(self):
        game = json.loads(self.png.with_suffix(".json").read_text(encoding="utf-8"))["game"]
        with self.assertRaises(audit.Mismatch):
            audit.check_light(game, "", forced=False)
        game["overrides"]["forcedWeather"] = False
        audit.check_light(game, "", forced=False)
        with self.assertRaises(audit.Mismatch):
            audit.check_light(game, "")

    def test_viewport_fog_flag_alone_cannot_establish_no_mist_on_a_walk(self):
        game = json.loads(self.png.with_suffix(".json").read_text(encoding="utf-8"))["game"]
        game["overrides"]["fog"] = False
        with self.assertRaisesRegex(ValueError, "missing diagnostic"):
            audit.check_light(game, "nohaze")
        game["diagnostics"] = dict(fixedApplied=False, fixedEV100=None, appliedFrameId=game["frameId"],
                                   neutralRequested=False, neutralApplied=False, mistHidden=True)
        self.assertTrue(audit.check_light(game, "nohaze")["mistHidden"])
        game["diagnostics"]["fixedApplied"] = True
        with self.assertRaises(audit.Mismatch):
            audit.check_light(game, "nohaze")

    def diagnostic(self, condition="rain", *, view=None, ev=-3, neutral=False, **overrides):
        """Reproduce the capture tool's diagnostic folder and normalized sidecar using a synthetic source frame."""
        view = view or self.view
        path = self.pair(view=view) if view != self.view else self.png
        game = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["game"]
        if condition.startswith("noon"):
            game["clock"].update(tickInDay=21600, paused=True)
            game["weather"].update(state="Clear", currentState="Clear", targetState="Clear", rain=0, mist=.05)
            game["weatherHistory"][0].update(currentState="Clear", targetState="Clear", tickInDay=21600)
            game.update(lampWeight=0, puddle=0, wetness=0)
            game["overrides"].update(lampEmissionWeight=0, lampSpillWeight=0, hallLampIntensity=0, hallLampVisible=False)
        else:
            game["clock"].update(tickInDay=33300, paused=True)
        if ev is not None:
            game["ev100"] = ev
            game["adaptation"]["exposure"] = 2.0 ** (-ev)
        args = [] if ev is None else [f"-MurimFixedEV={ev:.6f}"]
        if neutral:
            args.append("-MurimNeutral")
        tag = hashlib.sha256(json.dumps(args).encode()).hexdigest()[:12]
        target = self.source / "diagnostics" / tag / "low" / f"{view}__{condition}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        game["filename"] = audit.capture.shot_name(view, condition, "low")
        game["overrides"].update(overrides)
        game["diagnostics"] = dict(fixedApplied=ev is not None, fixedEV100=ev, appliedFrameId=game["frameId"],
                                   neutralRequested=neutral, neutralApplied=neutral, mistHidden=condition.endswith("-nohaze"))
        raw = target.with_suffix(".meta.json")
        raw.write_text(json.dumps(game), encoding="utf-8")
        audit.capture.record(target, raw, view, condition, "low", self.build, args)
        return target.with_suffix(".json")

    def test_fixed_neutral_pair_is_separate_and_requires_same_frame_mist_control(self):
        control = self.diagnostic("rain-nohaze", neutral=True, fog=False)
        self.diagnostic(neutral=True)
        args = (self.source, self.build, "editor-offscreen", ["low"], [self.view], ["rain", "rain-nohaze"])
        result = audit.audit(*args, fixed_ev=-3, neutral=True)
        self.assertEqual(result["counts"], {"READY": 2})
        self.assertEqual(result["stage"], "A")
        self.assertEqual(self.report()["stage"], "B")
        self.assertTrue(all(row["diagnosticOnly"] for row in result["shots"]))
        self.assertTrue(result["shots"][1]["diagnostics"]["mistHidden"])
        self.assertFalse(self.report()["shots"][0]["diagnosticOnly"])
        original = json.loads(control.read_text(encoding="utf-8"))
        for key, value in (("mistHidden", False), ("appliedFrameId", 54), ("fixedApplied", False),
                           ("neutralApplied", False), ("neutralRequested", False), ("fixedEV100", -1)):
            with self.subTest(key=key):
                data = json.loads(json.dumps(original))
                data["game"]["diagnostics"][key] = value
                control.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(audit.audit(*args, fixed_ev=-3, neutral=True)["counts"], {"READY": 1, "FAIL": 1})

    def test_fixed_requested_value_cannot_replace_measured_ev(self):
        path = self.diagnostic(ev=0)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["ev100"] = data["game"]["ev100"] = -3
        data["game"]["adaptation"]["exposure"] = 8
        path.write_text(json.dumps(data), encoding="utf-8")
        args = (self.source, self.build, "editor-offscreen", ["low"], [self.view], ["rain"])
        result = audit.audit(*args, fixed_ev=0)
        self.assertEqual(result["shots"][0]["reason"], "measured exposure missed fixed EV100")
        self.assertEqual(audit.audit(*args, fixed_ev=1)["counts"], {"BLOCKED": 1})
        self.diagnostic(ev=None, neutral=True)
        self.assertEqual(audit.audit(*args, neutral=True)["counts"], {"READY": 1})

    def test_adaptive_shot_cannot_pass_with_leaked_diagnostics(self):
        sidecar = self.png.with_suffix(".json")
        controlled = self.diagnostic()
        data = json.loads(controlled.read_text(encoding="utf-8"))
        for args, status in ((data["exec"], "BLOCKED"), ([], "FAIL")):
            data["exec"] = args
            sidecar.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(self.report()["counts"], {status: 1})
        del data["game"]["diagnostics"]
        data["game"]["overrides"]["staffBaseZCm"] = 1000
        sidecar.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.report()["counts"], {"BLOCKED": 1})

    def test_bloom_switch_must_match_the_control(self):
        self.diagnostic("rain-nobloom", bloom=False)
        self.diagnostic("rain", bloom=False)
        result = audit.audit(self.source, self.build, "editor-offscreen", ["low"], [self.view],
                             ["rain", "rain-nobloom"], fixed_ev=-3)
        self.assertEqual([row["status"] for row in result["shots"]], ["FAIL", "BLOCKED"])
        self.assertFalse(result["shots"][1]["bloom"])

    def test_one_lamp_change_at_a_time_preserves_the_other_lights_and_sky(self):
        conditions = ["rain", "rain-nobloom", "rain-noemission", "rain-nolamps"]
        self.diagnostic(ev=-2.91)
        self.diagnostic("rain-nobloom", ev=-2.91, bloom=False)
        self.diagnostic("rain-noemission", ev=-2.91, lampEmissionWeight=0)
        path = self.diagnostic("rain-nolamps", ev=-2.91, lampSpillWeight=0, hallLampVisible=False, hallLampIntensity=0)
        args = (self.source, self.build, "editor-offscreen", ["low"], [self.view], conditions)
        result = audit.audit(*args, fixed_ev=-2.91)
        self.assertEqual(result["counts"], {"READY": 4})
        for row in result["shots"][1:]:
            self.assertEqual(row["comparison"]["sha256"], result["shots"][0]["sha256"])
        original = path.read_text(encoding="utf-8")
        for key, value in (("overrides.spotLights", False), ("overrides.pointLights", False),
                           ("overrides.hallLampIntensity", .1), ("overrides.hallLampVisible", True),
                           ("overrides.lampEmissionWeight", 0), ("overrides.lampSpillWeight", .5),
                           ("clock.paused", False), ("clock.tickInDay", 33301), ("weather.mist", .6)):
            with self.subTest(key=key):
                data = json.loads(original)
                section, field = key.split(".")
                data["game"][section][field] = value
                data.update(clock=data["game"]["clock"], weather=data["game"]["weather"])
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(audit.audit(*args, fixed_ev=-2.91)["counts"], {"READY": 3, "FAIL": 1})

    def test_noon_lamp_override_cannot_move_the_simulation_schedule(self):
        self.diagnostic("noon", ev=0)
        self.diagnostic("noon-nolamps", ev=0)
        path = self.diagnostic("noon-lampson", ev=0, lampEmissionWeight=1, lampSpillWeight=1,
                               hallLampVisible=True, hallLampIntensity=62.4)
        args = (self.source, self.build, "editor-offscreen", ["low"], [self.view], ["noon", "noon-nolamps", "noon-lampson"])
        result = audit.audit(*args, fixed_ev=0)
        self.assertEqual(result["counts"], {"READY": 3})
        self.assertEqual(result["shots"][2]["lampWeight"], 0)
        self.assertEqual(result["shots"][2]["lampSpillWeight"], 1)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["game"]["lampWeight"] = .005
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(audit.audit(*args, fixed_ev=0)["counts"], {"READY": 2, "FAIL": 1})

    def test_actual_hall_lamp_and_cached_spill_are_distinct_from_the_mpc(self):
        game = json.loads(self.png.with_suffix(".json").read_text(encoding="utf-8"))["game"]
        flags = game["overrides"]
        flags.update(lampSpillWeight=.495, hallLampIntensity=30.888)
        audit.check_lamps(game, "")
        flags.update(lampEmissionWeight=.495)
        with self.assertRaisesRegex(audit.Mismatch, "emission"):
            audit.check_lamps(game, "")
        flags.update(lampEmissionWeight=.5, lampSpillWeight=0, hallLampIntensity=.02, hallLampVisible=False)
        with self.assertRaisesRegex(audit.Mismatch, "intensity"):
            audit.check_lamps(game, "nolamps")

    def test_missing_hall_observation_blocks_even_an_ordinary_still(self):
        path = self.png.with_suffix(".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in audit.LAMP_FIELDS:
            del data["game"]["overrides"][key]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.report()["counts"], {"BLOCKED": 1})

    def test_restored_adaptive_family_is_valid_in_a_mixed_fog_batch(self):
        path = self.png.with_suffix(".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["game"]["diagnostics"] = dict(fixedApplied=False, fixedEV100=None, appliedFrameId=55,
                                            neutralRequested=False, neutralApplied=False, mistHidden=False)
        path.write_text(json.dumps(data), encoding="utf-8")
        row = self.report()["shots"][0]
        self.assertEqual(row["status"], "READY")
        self.assertFalse(row["diagnosticOnly"])
        self.assertFalse(row["diagnostics"]["mistHidden"])

    def test_staff_requires_the_registered_lift_and_same_receiver(self):
        view = "SJ-04-shadow"
        args = (self.source, self.build, "editor-offscreen", ["low"], [view], ["rain-staff0", "rain-staff10"])
        self.diagnostic("rain-staff0", view=view, staffLiftCm=0, staffBaseZCm=1000)
        for lift, base, expected in [(10, 1010, {"READY": 2}), (10, 1011, {"FAIL": 2}),
                                     (100, 1100, {"READY": 1, "FAIL": 1}), (False, 1000, {"READY": 1, "BLOCKED": 1})]:
            with self.subTest(lift=lift, base=base):
                self.diagnostic("rain-staff10", view=view, staffLiftCm=lift, staffBaseZCm=base)
                self.assertEqual(audit.audit(*args, fixed_ev=-3)["counts"], expected)

    def test_packaged_player_viewport_requires_its_own_binary_and_manifest(self):
        self.pair(packaged=True)
        build = dict(self.build, packaged=True, packageSha256="e" * 64)
        args = (self.source, build, "packaged-viewport", ["low"], [self.view], ["rain"])
        self.assertEqual(audit.audit(*args)["counts"], {"READY": 1})
        build["gameModuleSha256"] = "0" * 64
        self.assertEqual(audit.audit(*args)["counts"], {"BLOCKED": 1})

    def test_cli_writes_a_separate_report_for_missing_low_and_epic_shots(self):
        manifest = self.source / "build.json"
        manifest.write_text(json.dumps(self.build), encoding="utf-8")
        target = self.source / "report.json"
        with contextlib.redirect_stderr(io.StringIO()):
            code = audit.main(["--build-manifest", str(manifest), "--source", str(self.source),
                               "--views", self.view, "--conditions", "rain,noon", "--output", str(target)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["counts"], {"READY": 1, "BLOCKED": 3})


if __name__ == "__main__":
    unittest.main()
