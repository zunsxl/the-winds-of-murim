"""Offline checks for PT-35. The mock launcher writes only into a temporary capture folder."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import presets


def occlusion(preset):
    return {"r.DistanceFieldAO": 1, "r.AOQuality": 2 if preset in ("Epic", "Cinematic") else 1,
            "r.AmbientOcclusionLevels": 1 if preset == "Low" else -1,
            "r.Lumen.DiffuseIndirect.Allow": 0 if preset == "Low" else 1}


class PresetTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.hook = self.root / "hook"
        self.hook.mkdir()
        self.out = self.root / "presets"
        self.report = self.hook / presets.REPORT
        self.build = {"commit": "fixture", "mapSha256": "1" * 64, "gameModuleSha256": "2" * 64,
                      "atmosphereSha256": "3" * 64, "cityInputsSha256": "5" * 64}
        for change in (patch("sys.stdout", new_callable=io.StringIO),
                       patch.object(presets.capture, "HOOK_OUT", self.hook),
                       patch.object(presets.capture, "build_facts", side_effect=self.build.copy),
                       patch.object(presets, "map_is_inspected", return_value=True),
                       patch.multiple(presets, ROOT=self.root, OUT=self.out, LOGS=self.root)):
            change.start()
            self.addCleanup(change.stop)

    def sweep(self, run_id="current", trial=presets.PT35):
        png = io.BytesIO()
        Image.new("L", (1920, 1080), 80).save(png, "PNG")
        records = []
        header = {"schemaVersion": 1, "checkId": trial.check, "runId": run_id}
        for index, preset in enumerate(trial.order):
            for view, (subject, _) in presets.SUBJECTS.items():
                records.append({"subjectId": subject, "requestedPreset": preset, "effectivePreset": preset,
                                "qualityPreset": preset,
                                "visibleAnchorFraction": 0.75, "obstructed": False})
                path = self.hook / presets.frame(index, view, trial)
                path.write_bytes(png.getvalue())
                x, y, z, yaw, pitch = presets.pose(view)
                meta = dict(header, filename=path.name, effectivePreset=preset, graphicsQualityPreset=preset,
                            scalabilityLevel=presets.ORDER.index(preset), renderScalePct=100, occlusion=occlusion(preset),
                            seed="20260101", frameId=len(records), packaged=False, captureMethod="offscreenViewport",
                            expectedWidth=1920, expectedHeight=1080, observedViewportWidth=1920,
                            observedViewportHeight=1080, observedBackbufferWidth=1920, observedBackbufferHeight=1080,
                            screenPercentageActual=100, activeUpscalerRenderer="TSR", lensBlocked=False,
                            wetness=0, puddle=0, sunSimDeg=53, sunRenderedDeg=53, sunLux=8.6, ev100=-0.5,
                            clock=dict(year=1, season=0, day=3, tickInDay=21608),
                            weather=dict(state="Clear", rain=0, snow=0, blendAlpha=1),
                            cameraPose=dict(eyeXCm=x, eyeYCm=y, eyeZCm=z, yawDeg=yaw % 360, pitchDeg=pitch, fovDeg=75))
                path.with_suffix(".meta.json").write_text(json.dumps(meta), encoding="utf-8")
        report = self.hook / trial.report
        report.write_text(json.dumps(dict(header, records=records, entryCount=len(records))), encoding="utf-8")

    def test_script_matches_registered_sweep(self):
        path = presets.capture.SCRIPTS / "PT-35-presets.json"
        script = presets.script()
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), script)
        switches = [step["target"] for step in script["steps"] if step["op"] == "ui_set_graphics_preset"]
        self.assertEqual(switches, ["Low", "Medium", "High", "Epic", "Cinematic", "Low"])
        self.assertEqual(len(script["evidence"]), 19)

    def test_tower_probe_lands_inside_the_staged_fire_deck_beam(self):
        import numpy as np
        from tools.shuangjin.arch.check_stairs import read_faces
        from tools.shuangjin.common.frame import STAGE, load_city, ue

        def staged(name, key):
            return json.loads((STAGE / name).read_text(encoding="utf-8"))[key]

        lot, = [r for r in load_city()["lots"] if r["id"] == "D6-02"]
        shell, = [r for r in staged("Placements/landmarks.json", "rows") if r["mesh"] == "SM_SignalTower_Shell"]
        self.assertEqual((shell["owner"], shell["yaw"], lot["yaw"]), (lot["id"], 0, 0))
        np.testing.assert_allclose(shell["at"], ue(lot["e"], lot["s"], lot["floor"]), atol=.01)
        tower, = [r for r in staged("Placements/rooms_landmarks.json", "lots") if r["lot"] == lot["id"]]
        deck, = [r for r in tower["rooms"] if r["id"] == "D6-02_Fire"]

        subject, point = presets.SUBJECTS["SJ-03-centre"]
        self.assertEqual(subject, "LM_SignalTower")
        eye = presets.pose("SJ-03-centre")
        self.assertEqual(eye, (6600, -1600, 1160, 123.565, 2.803))
        target = np.array(ue(*point))
        # The beam crosses the original camera-to-beacon bearing. Check the intersection to one centimetre.
        centre = np.array(shell["at"])
        along = (target[1] - centre[1]) / (eye[1] - centre[1])
        self.assertAlmostEqual(target[0], centre[0] + along * (eye[0] - centre[0]), delta=1)
        x, y, z = (target - centre) / [100, -100, 100]  # FBX metres, positive Y north
        self.assertAlmostEqual(z, deck["floor"] - .05)
        self.assertAlmostEqual(y, 4.05)

        mesh, = [m for m in staged("Manifest/Landmarks.json", "meshes") if m["name"] == shell["mesh"]]
        faces, slots = read_faces(mesh, np.eye(3))
        wood = faces[slots == mesh["slots"].index("Timber_Dark")]
        # Opposite vertical faces of the 10 cm rim must enclose the probe at its actual height.
        lo, hi = wood.min(axis=1), wood.max(axis=1)
        cover = (lo[:, 0] < x) & (hi[:, 0] > x) & (lo[:, 2] < z) & (hi[:, 2] > z)
        for face_y in (y - .05, y + .05):
            self.assertTrue(np.any(cover & (abs(wood[:, :, 1] - face_y) < 1e-5).all(axis=1)))

    def test_control_changes_only_preset_targets_and_output_names(self):
        sweep = presets.script()
        control = presets.script(presets.LOW_CONTROL)
        self.assertEqual(control["resolution"], sweep["resolution"])
        self.assertNotEqual(control["id"], sweep["id"])
        self.assertTrue(set(control["evidence"]).isdisjoint(sweep["evidence"]))
        self.assertEqual(len(set(control["evidence"])), 19)
        self.assertEqual(len(sweep["steps"]), len(control["steps"]))
        for original, measured in zip(sweep["steps"], control["steps"]):
            expected = dict(original)
            if original["op"] in ("ui_set_graphics_preset", "assert_graphics_state"):
                expected["target"] = "Low"
            if original["op"] in ("assert_graphics_state", "probe_subject"):
                expected.update(requestedPreset="Low", expectedEffectivePreset="Low")
            if "output" in original:
                expected["output"] = control["evidence"][sweep["evidence"].index(original["output"])]
            self.assertEqual(measured, expected)

    def test_occlusion_requires_actual_integers_at_every_level_and_restoration(self):
        self.sweep()
        view = "SJ-01-crown"
        for index, preset in enumerate(presets.ORDER):
            path = self.hook / presets.frame(index, view)
            sidecar = path.with_suffix(".meta.json")
            data = json.loads(sidecar.read_text(encoding="utf-8"))
            current = occlusion(preset)
            for key, value in current.items():
                for wrong in (None, bool(value), float(value), str(value), value + 1):
                    with self.subTest(index=index, key=key, wrong=wrong):
                        changed = dict(current)
                        if wrong is None:
                            del changed[key]
                        else:
                            changed[key] = wrong
                        sidecar.write_text(json.dumps(dict(data, occlusion=changed)), encoding="utf-8")
                        with self.assertRaises(ValueError):
                            presets.check_frame(path, view, preset, "current")
            sidecar.write_text(json.dumps(data), encoding="utf-8")
        for wrong in (None, [], {}, occlusion("Cinematic")):
            sidecar.write_text(json.dumps(dict(data, occlusion=wrong)), encoding="utf-8")
            measurements = {}
            faults = presets.validate("current", measurements=measurements)
            self.assertEqual(len(faults), 1)
            self.assertIn(presets.frame(5, view), faults[0])
            self.assertEqual(measurements["frames"][15]["occlusion"], wrong)

    def test_low_mean_absolute_drift_is_inclusive_per_view(self):
        self.sweep()
        final = self.hook / presets.frame(5, "SJ-04-hall")
        Image.new("L", presets.SIZE, 82).save(final)
        self.assertEqual(presets.validate("current"), [])
        # Same global mean as the first frame, with opposite shifts on its two halves.
        changed = Image.new("L", presets.SIZE, 77)
        changed.paste(83, (960, 0, 1920, 1080))
        changed.save(final)
        faults = presets.validate("current")
        self.assertEqual(len(faults), 1)
        self.assertIn("SJ-04-hall: Low did not come back", faults[0])

    def test_stale_incomplete_or_invalid_report_fails(self):
        self.sweep()
        self.assertTrue(presets.check_probes("another-run"))
        data = json.loads(self.report.read_text(encoding="utf-8"))
        rows = data["records"]
        for bad_rows in (rows[:-1], rows + rows[:1], [None] + rows[1:], [rows[1], rows[0]] + rows[2:],
                         rows[3:6] + rows[:3] + rows[6:]):
            self.report.write_text(json.dumps(dict(data, records=bad_rows)), encoding="utf-8")
            self.assertTrue(presets.check_probes("current"))
        for change in (dict(obstructed=True), dict(visibleAnchorFraction=0.5), dict(visibleAnchorFraction=True),
                       dict(effectivePreset="Epic"), dict(qualityPreset="Epic"),
                       dict(requestedPreset="Medium"), dict(effectivePreset=None, graphicsQualityPreset="Low")):
            with self.subTest(change=change):
                bad_rows = [dict(rows[0], **change)] + rows[1:]
                self.report.write_text(json.dumps(dict(data, records=bad_rows)), encoding="utf-8")
                self.assertTrue(presets.check_probes("current"))
        self.report.write_text("{", encoding="utf-8")
        self.assertTrue(presets.check_probes("current"))
        self.report.unlink()
        self.assertTrue(presets.check_probes("current"))

    def test_screenshots_and_sidecars_are_required_for_every_preset(self):
        self.sweep()
        missing = self.hook / presets.frame(1, "SJ-03-centre")
        missing.unlink()
        corrupt = self.hook / presets.frame(2, "SJ-03-centre")
        corrupt.write_bytes(b"truncated")
        invalid = self.hook / presets.frame(3, "SJ-01-crown")
        invalid.with_suffix(".meta.json").write_text("[]", encoding="utf-8")
        absent = self.hook / presets.frame(4, "SJ-04-hall")
        absent.with_suffix(".meta.json").unlink()
        wrong_size = self.hook / presets.frame(5, "SJ-04-hall")
        Image.new("L", (64, 64), 80).save(wrong_size)
        faults = presets.validate("current")
        self.assertEqual([f.split(":")[0] for f in faults],
                         [p.name for p in (missing, corrupt, invalid, absent, wrong_size)])

    def test_frame_rejects_mislabelled_capture(self):
        self.sweep()
        path = self.hook / presets.frame(2, "SJ-04-hall")
        sidecar = path.with_suffix(".meta.json")
        data = json.loads(sidecar.read_text(encoding="utf-8"))
        for key, value in (("runId", "previous"), ("checkId", "PT-29"), ("scalabilityLevel", -1),
                           ("seed", "old"), ("captureMethod", "sceneCapture"), ("frameId", None),
                           ("renderScalePct", 80),
                           ("filename", "other.png"), ("effectivePreset", "Custom"), ("graphicsQualityPreset", "Low"),
                           ("screenPercentageActual", 75), ("observedBackbufferHeight", 720), ("lensBlocked", True),
                           ("weather", {"state": "Rain"}), ("cameraPose", dict(data["cameraPose"], yawDeg=12))):
            with self.subTest(key=key):
                sidecar.write_text(json.dumps(dict(data, **{key: value})), encoding="utf-8")
                with self.assertRaises(ValueError):
                    presets.check_frame(path, "SJ-04-hall", "High", "current")
        sidecar.write_text(json.dumps(dict(data, frameId=1)), encoding="utf-8")
        self.assertTrue(any("out-of-order" in s for s in presets.validate("current")))

    def launch(self, args, log, env, success):
        self.assertEqual(list(self.hook.iterdir()), [])
        self.assertEqual(success, "Playtest script finished: PASS")
        (self.root / log).write_text(f"Load map complete {presets.capture.MAP}\n{success}\n", encoding="utf-8")
        self.sweep(next(arg.split("=")[1] for arg in args if arg.startswith("-PlaytestRunId=")))
        return 0

    def test_complete_sweep_replaces_stale_evidence_and_preserves_run_id(self):
        self.sweep("old")
        with patch.object(presets, "launch", self.launch), patch.object(presets.capture, "sheet"):
            self.assertEqual(presets.main(), 0)
        report = json.loads((self.out / presets.REPORT).read_text(encoding="utf-8"))
        run_id = report["runId"]
        self.assertNotEqual(run_id, "old")
        self.assertEqual((report["status"], report["maxLowDrift"], report["diagnosticOnly"]), ("PASS", 2, False))
        self.assertEqual(report["lowDrift"], dict.fromkeys(presets.SUBJECTS, 0))
        for frame_id, entry in enumerate(report["frames"], 1):
            preset = presets.ORDER[(frame_id - 1) // 3]
            self.assertEqual(entry["frameId"], frame_id)
            self.assertEqual(entry["occlusion"], occlusion(preset))
            self.assertEqual(entry["preset"], preset)
        self.assertEqual(len(report["frames"]), 18)
        files = list(self.out.glob("*.png"))
        self.assertEqual(len(files), 18)
        for file in files:
            data = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(data["game"]["runId"], run_id)
            self.assertEqual(data["build"], self.build)
            self.assertEqual(data["sha256"], presets.capture.digest(file))

    def test_low_control_reports_even_large_drift_without_overwriting_the_failed_switches(self):
        view = "SJ-04-hall"

        def drift(args, log, env, success):
            control = "low-control" in log
            trial = presets.LOW_CONTROL if control else presets.PT35
            plan = self.root / next(arg.split("=")[1] for arg in args if arg.startswith("-PlaytestScript="))
            self.assertEqual(json.loads(plan.read_text(encoding="utf-8")), presets.script(trial))
            self.assertIn(f"-MurimPlaytestIni=Saved/Playtest/crossings_{trial.stem}.ini", args)
            (self.root / log).write_text(f"Load map complete {presets.capture.MAP}\n{success}\n", encoding="utf-8")
            self.sweep(next(arg.split("=")[1] for arg in args if arg.startswith("-PlaytestRunId=")), trial)
            Image.new("L", presets.SIZE, 84).save(self.hook / presets.frame(5, view, trial))
            return 0

        with patch.object(presets, "launch", drift), patch.object(presets.capture, "sheet") as sheet:
            self.assertEqual(presets.main(), 1)
            failure, = (self.root / "Saved/Crossings").glob("presets-failure-*.json")
            failed = json.loads(failure.read_text(encoding="utf-8"))
            self.assertEqual((failed["status"], failed["lowDrift"][view]), ("FAIL", 4))
            self.assertEqual(failed["frames"][-1]["occlusion"], occlusion("Low"))
            original = {file: file.read_bytes() for file in self.root.rglob("*") if file.is_file()}
            self.assertEqual(presets.main(["--low-control"]), 0)
            self.assertTrue(all(file.read_bytes() == data for file, data in original.items()))
            sheet.assert_called_once()
            self.assertEqual(sheet.call_args.args[1].name, "presets-low-control.jpg")
        self.assertFalse(self.out.exists())
        trial = presets.LOW_CONTROL
        folder = self.out.with_name(trial.stem)
        report = json.loads((folder / trial.report).read_text(encoding="utf-8"))
        self.assertEqual((report["status"], report["maxLowDrift"], report["diagnosticOnly"]),
                         ("DIAGNOSTIC", None, True))
        self.assertEqual(report["lowDrift"], {"SJ-01-crown": 0, "SJ-03-centre": 0, view: 4})
        self.assertEqual(len(report["frames"]), 18)
        self.assertEqual(len(list(folder.glob("*.png"))), 18)
        self.assertTrue(all(frame["occlusion"] == occlusion("Low") for frame in report["frames"]))

    def test_low_control_cannot_skip_probes_or_use_official_sidecars(self):
        trial = presets.LOW_CONTROL
        self.sweep(trial=trial)
        path = self.hook / trial.report
        report = json.loads(path.read_text(encoding="utf-8"))
        for bad in (None, dict(report["records"][1], effectivePreset="High")):
            records = [bad, *report["records"][1:]]
            path.write_text(json.dumps(dict(report, records=records)), encoding="utf-8")
            self.assertTrue(presets.check_probes("current", trial))
        path.write_text(json.dumps(report), encoding="utf-8")
        frame = self.hook / presets.frame(1, "SJ-03-centre", trial)
        sidecar = frame.with_suffix(".meta.json")
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
        sidecar.write_text(json.dumps(dict(meta, checkId="PT-35")), encoding="utf-8")
        self.assertEqual(len(presets.validate("current", trial)), 1)

    def test_failed_assertions_cannot_publish_complete_frames(self):
        def failed(*args, **kwargs):
            self.launch(*args, **kwargs)
            return 1  # The engine log did not confirm success, despite complete screenshots.

        with patch.object(presets, "launch", failed):
            self.assertNotEqual(presets.main(), 0)
        self.assertTrue(self.report.exists())
        self.assertFalse(self.out.exists())

    def test_wrong_map_cannot_publish_complete_frames(self):
        def wrong_map(*args, **kwargs):
            self.launch(*args, **kwargs)
            (self.root / presets.LOG).write_text(f"Load map complete {presets.capture.MAP}_Other\n"
                                                  "Playtest script finished: PASS\n", encoding="utf-8")
            return 0

        with patch.object(presets, "launch", wrong_map):
            self.assertNotEqual(presets.main(), 0)
        self.assertFalse(self.out.exists())

    def test_changed_build_cannot_publish_complete_frames(self):
        with patch.object(presets, "launch", self.launch), patch.object(
                presets.capture, "build_facts", side_effect=[self.build, dict(self.build, mapSha256="4" * 64)]):
            self.assertNotEqual(presets.main(), 0)
        self.assertTrue(self.report.exists())
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
