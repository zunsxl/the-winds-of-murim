"""Offline contract tests. All readings below are in-memory unit fixtures."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import air_pass as air


def fixture(stem):
    rows = []
    for repeat in (0, 1):
        for pockets in (True, False):
            for distance, ratio in ((6, .92), (35, .81), (100, .60), (253, .27)):
                if pockets:
                    ratio -= .05
                ratio += .01 * repeat
                depths = dict(lightDepthCm=distance * 100, darkDepthCm=distance * 100)
                rows.append(dict(pockets=pockets, distanceM=distance, repeat=repeat,
                                 off=dict(light=.6, dark=.1, **depths), on=dict(light=.2 + ratio / 2, dark=.2, **depths),
                                 ratio=ratio))
    return dict(schemaVersion=1, checkId=stem, runId=stem, seed="20260101", frameId=333,
                effectivePreset="Epic", scalabilityLevel=3, captureSource="SCS_SceneColorSceneDepth",
                resolution=[256, 256], cameraCm=[-25900, 5500, 160], samplePixels=[16, 8],
                preExposure=1.0, yawDeg=0, pitchDeg=0, fovDeg=8, cardPixels=64, pocketCount=8,
                cardKeyLux=4, cardLightChannel=2,
                clock=dict(year=1, season=0, day=3, tickInDay=33300, paused=True),
                weather=dict(state="Rain", currentState="Rain", targetState="Rain", rain=1, snow=0, blendAlpha=1),
                rows=rows)


def take(stem):
    data = fixture(stem)
    return dict(runId=stem, pocketCount=data["pocketCount"], samples=air.read_probe(data, stem, "epic", "rain"))


class AirProbe(unittest.TestCase):
    def test_script_freezes_after_settling_at_native_preset(self):
        for preset, target, size in (("epic", "Epic", [2560, 1440]), ("low", "Low", [1920, 1080])):
            for condition, tick, state in (("rain", 33300, 2), ("noon", 21600, 0)):
                plan = air.script(preset, condition, "fixture")
                self.assertEqual(plan["kind"], "Measure")
                self.assertEqual(plan["resolution"], size)
                self.assertEqual(plan["evidence"], ["fixture.json"])
                steps = plan["steps"]
                self.assertEqual(steps[1]["target"], target)
                ops = [s["op"] for s in steps]
                self.assertNotIn("capture_screenshot", ops)
                self.assertEqual(ops.count("measure_air"), 1)
                self.assertEqual(steps[-2], dict(op="measure_air", output="fixture.json"))
                self.assertEqual([s["flag"] for s in steps if s["op"] == "force_clock"], [False, True])
                after = steps[ops.index("wait_ready") + 1:]
                self.assertTrue(after[0]["flag"])
                self.assertEqual(after[0]["tickInDay"], tick)
                self.assertEqual(after[1], dict(op="force_weather", speed=state, flag=True))
                self.assertGreater(after[2]["frames"], 0)

    def test_dry_run_and_preset_selection(self):
        with patch.object(air, "run") as runner, contextlib.redirect_stdout(io.StringIO()) as screen:
            self.assertEqual(air.main(["--dry-run", "--condition", "both"]), 0)
            self.assertEqual(len(screen.getvalue().splitlines()), 4)
            runner.assert_not_called()
            self.assertEqual(air.main([]), 0)
            runner.assert_called_once_with(("epic", "low"), ("rain",), False)

    def test_missing_file_blocks_even_if_script_succeeded(self):
        with tempfile.TemporaryDirectory() as output:
            root = Path(output)

            def no_probe(args, name, env, success):
                (root / name).write_text(f"Load map complete {air.capture.MAP}\n{success}\n", encoding="utf-8")
                return 0

            with patch.multiple(air.capture, ROOT=root, SHOTS=root, HOOK_OUT=root, launch=no_probe,
                                map_is_inspected=lambda: True, build_facts=lambda: dict(dict.fromkeys(air.audit.BUILD_KEYS, "x"), dirty=False)), \
                    patch.object(air, "LOGS", root), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(air.main(["--preset", "low"]), 1)
            report = json.loads(next(root.rglob("report.json")).read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "BLOCKED")
            self.assertIsNone(report["artVerdict"])
            self.assertEqual(report["groups"][0]["takes"], [])

    def test_an_uncommitted_build_is_refused_or_labelled(self):
        for flags, status in (([], None), (["--diagnostic"], "DIAGNOSTIC")):
            with self.subTest(flags), tempfile.TemporaryDirectory() as output:
                root = Path(output)
                with patch.multiple(air.capture, ROOT=root, SHOTS=root, map_is_inspected=lambda: True,
                                    build_facts=lambda: dict(dict.fromkeys(air.audit.BUILD_KEYS, "x"), dirty=True)), \
                        patch.object(air, "measure", return_value={}) as measure, \
                        patch.object(air, "summarize", return_value=[]), contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()) as said:
                    self.assertEqual(air.main(["--preset", "low", *flags]), 0 if flags else 1)
                self.assertEqual(measure.called, bool(flags))
                reports = [json.loads(p.read_text(encoding="utf-8")) for p in root.rglob("report.json")]
                self.assertEqual([(r["status"], r["evidence"]) for r in reports], [(status, "diagnostic")] if status else [])
                self.assertEqual("uncommitted" in said.getvalue(), not flags)

    def test_low_clear_and_unclamped_high_retention(self):
        data = fixture("low-clear")
        data.update(effectivePreset="Low", scalabilityLevel=0)
        data["clock"]["tickInDay"] = 21600
        data["weather"].update(state="Clear", currentState="Clear", targetState="Clear", rain=0)
        row = data["rows"][0]
        row["on"]["light"] = .8
        row["ratio"] = 1.2
        readings = air.read_probe(data, "low-clear", "low", "noon")
        self.assertAlmostEqual(readings[0]["retention"], 1.2)
        self.assertAlmostEqual(readings[0]["deltaOn"], .6)

    def test_rejects_stale_or_uncontrolled_measurements(self):
        for key, value in (("runId", "other"), ("seed", "2"), ("cameraCm", [0, 0, 0]),
                           ("cardKeyLux", 0), ("cardLightChannel", 0),
                           ("effectivePreset", "Low"), ("scalabilityLevel", 0), ("preExposure", .3),
                           ("captureSource", "SCS_FinalColorLDR"), ("cardPixels", 32), ("pocketCount", 0),
                           ("weather.rain", .9), ("weather.blendAlpha", 0), ("weather.targetState", "Clear"),
                           ("clock.paused", False), ("clock.tickInDay", 33301)):
            data = fixture("bad")
            root, _, field = key.partition(".")
            if field:
                data[root][field] = value
            else:
                data[root] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                air.read_probe(data, "bad", "epic", "rain")

    def test_rejects_occlusion_low_reference_inconsistent_ratio_and_nonfinite_data(self):
        for layer, field, value in (("on", "darkDepthCm", 0), ("off", "lightDepthCm", 602),
                                    ("off", "light", .10001), ("on", "light", float("inf")),
                                    ("off", "dark", float("nan")), ("", "ratio", .96), ("", "pockets", 1),
                                    ("", "distanceM", 99), ("", "repeat", True)):
            data = fixture("bad")
            row = data["rows"][0]
            (row[layer] if layer else row)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                air.read_probe(data, "bad", "epic", "rain")

    def test_missing_and_duplicate_probe_rows(self):
        data = fixture("bad")
        data["rows"].pop()
        with self.assertRaisesRegex(ValueError, "missing probe"):
            air.read_probe(data, "bad", "epic", "rain")
        data["rows"].append(data["rows"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            air.read_probe(data, "bad", "epic", "rain")

    def test_ranges_keep_controls_separate_and_require_independent_resets(self):
        takes = [take("A"), take("B")]
        with self.assertRaisesRegex(ValueError, "independent"):
            air.summarize([takes[0], takes[0]], "rain")
        combined, base = air.summarize(takes, "rain")
        self.assertTrue(combined["nearBelowProvisional90"])
        self.assertFalse(base["nearBelowProvisional90"])
        self.assertTrue(base["decreasingBeyondObservedVariation"])
        self.assertAlmostEqual(base["gap35To100"], .2)
        self.assertAlmostEqual(base["readings"][3]["mean"], .275)
        self.assertAlmostEqual(combined["readings"][0]["spread"], .01)
        # A single new reset reading overlaps the entire 35 m to 100 m drop.
        sample = next(s for s in takes[1]["samples"] if s["pockets"] and s["distanceM"] == 100)
        sample["retention"] = .8
        combined, base = air.summarize(takes, "rain")
        self.assertFalse(combined["decreasingBeyondObservedVariation"])
        self.assertTrue(base["decreasingBeyondObservedVariation"])
