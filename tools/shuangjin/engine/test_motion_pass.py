"""Offline tests of the inspection path and recorder contract. No Unreal process."""
import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.engine import motion_pass as motion

FORM_FLAGS = ["-MurimFixedEV=0.000000", "-MurimNeutral"]


def headings(plan):
    """(yaw, pitch) of every recorded frame, replayed as the hook steers: towards one waypoint until it is within 45 cm."""
    here, look, out, recording = None, None, [], False
    for step in plan["steps"]:
        if step["op"] == "set_camera_pose":
            here, look = [step[k] for k in "xyz"], (step["yaw"], step["pitch"])
        recording = (recording or step["op"] == "record_begin") and step["op"] != "record_end"
        if recording and step["op"] == "wait_frames":
            out += [look] * step["frames"]
        if step["op"] != "follow_route":
            continue
        for goal in step["waypointsCm"]:
            while (gap := math.dist(goal, here)) > 45:
                dx, dy, dz = (b - a for a, b in zip(here, goal))
                if not step["flag"]:
                    look = math.degrees(math.atan2(dy, dx)), math.degrees(math.atan2(dz, math.hypot(dx, dy)))
                here = [a + d * step["stepSpeedCmPerSec"] / 30 / gap for a, d in zip(here, (dx, dy, dz))]
                out.append(look)
    return out


def walk(plan, *, samples=None):
    """Replay the hook's 45 cm waypoint tolerance without collision geometry."""
    current = None
    heading = 0
    frames = 0
    stops = []
    max_turn = 0
    for step in plan["steps"]:
        if step["op"] == "set_camera_pose":
            current = tuple(step[k] for k in "xyz")
            heading = step["yaw"]
        if step["op"] != "follow_route":
            continue
        for goal in step["waypointsCm"]:
            while math.dist(goal, current) > 45:
                delta = [b - a for a, b in zip(current, goal)]
                distance = math.hypot(*delta)
                if not step["flag"]:
                    yaw = math.degrees(math.atan2(delta[1], delta[0]))
                    max_turn = max(max_turn, abs(math.remainder(yaw - heading, 360)))
                    heading = yaw
                stride = step["stepSpeedCmPerSec"] / 30
                current = tuple(a + stride * d / distance for a, d in zip(current, delta))
                if samples is not None:
                    samples.append(current)
                frames += 1
                if frames > 7200:
                    raise AssertionError("route overran the recording limit")
        stops.append(current)
    return stops, frames, max_turn


class NativeRoutes(unittest.TestCase):
    def test_walk_and_turn_remain_in_one_recording(self):
        for name in (*motion.ROUTES, "hall-steps"):
            with self.subTest(name=name):
                plan = motion.script(name, "epic", "rain", "test")
                steps = plan["steps"]
                ops = [s["op"] for s in steps]
                self.assertEqual(ops.count("record_begin"), 1)
                self.assertEqual(ops.count("record_end"), 1)
                start, end = ops.index("record_begin"), ops.index("record_end")
                active = steps[start + 1:end]
                self.assertEqual([s["op"] for s in active],
                                 ["wait_frames"] + ["follow_route", "wait_frames"] * (2 if name == "ridge" else 3))
                self.assertTrue(all(len(s["waypointsCm"]) <= 256 for s in active if s["op"] == "follow_route"))
                self.assertLess(len(json.dumps(plan)), 65536)
                stops, frames, max_turn = walk(plan)
                holds = sum(s["frames"] for s in active if s["op"] == "wait_frames")
                self.assertLessEqual(frames + holds, steps[start]["maxFrames"])
                self.assertLessEqual(steps[start]["maxFrames"], 7200)
                self.assertLess(max_turn, 6)
                self.assertLess(math.dist(stops[-1], motion.route(name)[0][:3]), 3)
                if name == "axis":
                    self.assertEqual(max_turn, 0)
                    self.assertLess(math.dist(stops[0], motion.pose("SJ-03-mid")[:3]), 3)
                    self.assertLess(math.dist(stops[1], motion.pose("SJ-03-west")[:3]), 3)
                if name in motion.HALL_APPROACHES:
                    self.assertEqual(ops[:start].count("interact_door"), 2)
                    self.assertGreater(stops[0][2], 1249)
                    self.assertLess(stops[-1][2], 1161)

    def test_the_view_turns_evenly_from_frame_to_frame(self):
        """The gate walk turned up to 4.5 degrees in one frame and not at all in the next, which looks like stutter."""
        for name in ("gate", "street", "hall", "hall-steps"):
            with self.subTest(name):
                seen = headings(motion.script(name, "low", "noon", "test"))
                turns = [math.remainder(b[0] - a[0], 360) for a, b in zip(seen, seen[1:])]
                self.assertLess(max(map(abs, turns)), 2.5)
                self.assertLess(max(abs(b - a) for a, b in zip(turns, turns[1:])), .8)
                self.assertLess(max(abs(b[1] - a[1]) for a, b in zip(seen, seen[1:])), 1.25)
                self.assertAlmostEqual(abs(math.remainder(seen[-1][0] - seen[0][0], 360)), 180, delta=3)

    def test_supplementary_hall_walk_follows_all_six_risers_both_ways(self):
        self.assertNotIn("hall-steps", motion.ROUTES)
        self.assertEqual(motion.route("hall-steps")[0], motion.route("hall")[0])
        plan = motion.script("hall-steps", "low", "rain", "test")
        samples = []
        walk(plan, samples=samples)
        foot, centre, base = motion.capture.plan_to_ue(302, 259, 10)
        seen = set()
        for (last, _, _), (x, y, z) in zip(samples, samples[1:]):
            if foot - 100 <= x <= foot + 580:
                self.assertAlmostEqual(y, centre, delta=motion.STRIDE / 2)
                risers = min(6, max(0, 1 + math.floor((x - foot) / 40)))
                seen.add((x > last, risers))
                self.assertAlmostEqual(z - base - risers * 15, 160, delta=9.)
        self.assertEqual(seen, {(inward, n) for inward in (True, False) for n in range(7)})

    def test_descent_keeps_the_next_treads_in_view_without_a_cut(self):
        self.assertNotIn("hall-descent", motion.ROUTES)
        x0, y0, z0 = motion.capture.plan_to_ue(302, 259, 10)
        for preset in ("epic", "low"):
            with self.subTest(preset=preset):
                plan = motion.script("hall-descent", preset, "rain", "test")
                ops = [s["op"] for s in plan["steps"]]
                self.assertEqual(ops.count("interact_door"), 2)
                self.assertEqual(ops.count("record_begin"), 1)
                self.assertEqual(ops[ops.index("record_begin") + 1:ops.index("record_end")],
                                 ["wait_frames", "follow_route", "wait_frames"])
                samples = []
                stops, frames, _ = walk(plan, samples=samples)
                self.assertLess(math.dist(stops[-1], motion.route("hall")[0][:3]), motion.STRIDE / 2)
                seen = headings(plan)
                self.assertEqual(len(seen), frames + 2 * motion.FPS)
                self.assertEqual(set(seen), {(180., -43.5)})
                # Count time in the inner 33 degrees of the 46.7 degree vertical
                # field. Actual occlusion and foot placement still need review.
                in_frame = [0] * 6
                for x, y, z in samples:
                    self.assertAlmostEqual(y, y0, delta=.1)
                    risers = min(6, max(0, 1 + math.floor((x - x0) / 40)))
                    self.assertAlmostEqual(z - z0 - risers * 15, 160, delta=9.)
                    for i in range(6):
                        dx = x - (x0 + i * 40)
                        pitch = math.degrees(math.atan2(z0 + (i + 1) * 15 - z, dx))
                        if -60 < pitch < -27:
                            in_frame[i] += 1
                self.assertGreaterEqual(min(in_frame), motion.FPS)

    def test_street_covers_each_lamp_transition_without_resetting_the_clock(self):
        for condition, tick, end in (("firstlight", 9360, 12150), ("dusk", 32400, 34200)):
            with self.subTest(condition=condition):
                plan = motion.script("street", "low", condition, "test")
                checks = plan["steps"]
                start = next(i for i, s in enumerate(checks) if s["op"] == "record_begin")
                clock = [s for s in checks[:start] if s["op"] == "force_clock"][-1]
                self.assertEqual(clock["tickInDay"], tick)
                self.assertEqual(clock["speed"], 1)
                self.assertFalse(clock["flag"])
                self.assertFalse(any(s["op"] == "force_clock" for s in checks[start:]))
                _, frames, _ = walk(plan)
                # Even without counting holds there is time for the whole change at 20 ticks per second.
                self.assertGreater(tick + frames * 20 / motion.FPS, end)
        self.assertEqual(motion.capture.CONDITIONS["dawn"][0], 7.25)

    def test_rain_return_finishes_before_the_beacon_lights(self):
        for preset in ("epic", "low"):
            with self.subTest(preset=preset):
                unlit = motion.script("axis", preset, "rainbefore", "test")
                evening = motion.script("axis", preset, "rain", "test")
                clocks = [s for s in unlit["steps"] if s["op"] == "force_clock"]
                self.assertEqual(clocks[-1]["tickInDay"], 32040)
                self.assertFalse(clocks[-1]["flag"])
                # Include all recorded holds, setup and an extra tick per leg.
                duration = len(headings(unlit)) * 20 / motion.FPS
                self.assertLess(32040 + duration + 16, 18 * motion.capture.TICKS_PER_HOUR)
                for step in clocks:
                    step["tickInDay"] = 33300
                self.assertEqual(unlit["steps"], evening["steps"])

    def test_waypoints_steer_one_frame_each_and_end_where_they_say(self):
        ways = [(1., 0., 0.)] * 7 + [(math.cos(a / 20), math.sin(a / 20), 0.) for a in range(1, 40)] + [(0., 0., 1.)] * 3
        marks, end = motion.waypoints((10., 20., 160.), ways)
        plan = {"steps": [{"op": "set_camera_pose", "x": 10., "y": 20., "z": 160., "yaw": 0, "pitch": 0}, {"op": "record_begin"},
                          {"op": "follow_route", "flag": False, "stepSpeedCmPerSec": 160, "waypointsCm": marks}]}
        self.assertEqual(len(marks), 41)
        for (yaw, pitch), (x, y, z) in zip(headings(plan), ways, strict=True):
            self.assertAlmostEqual(pitch, math.degrees(math.asin(z)), 5)
            if not z:
                self.assertAlmostEqual(yaw, math.degrees(math.atan2(y, x)), 5)
        self.assertLess(math.dist(end, [p + motion.STRIDE * sum(w[k] for w in ways) for k, p in enumerate((10., 20., 160.))]), 1e-6)

    def test_control_and_requested_preset(self):
        for preset, size in (("low", [1920, 1080]), ("epic", [2560, 1440])):
            plan = motion.script("gate", preset, "noon-nohaze", "test")
            self.assertEqual(plan["kind"], "Measure")
            self.assertEqual(plan["resolution"], size)
            self.assertIn({"op": "show_layer", "target": "fog", "flag": False}, plan["steps"])
            ui = next(s for s in plan["steps"] if s["op"] == "ui_set_graphics_preset")
            self.assertEqual((ui["target"], ui["renderScale"]), (preset.title(), 100.0))

    def test_controls_span_the_entire_live_take_and_restore_the_layer(self):
        for condition, target, shown in (("noon-lampson", "force_lamps", True),
                                         ("rain-noemission", "lamp_emission", False),
                                         ("rain-nolamps", "lamp_spill", False),
                                         ("night-nobloom", "bloom", False),
                                         ("rain-nostreaks", "weather_sprites", False),
                                         ("noon-nosun", "sun_and_moon", False),
                                         ("noon-nohaze", "fog", False)):
            with self.subTest(condition=condition):
                steps = motion.script("axis", "low", condition, "test")["steps"]
                ops = [s["op"] for s in steps]
                changes = [(i, s["flag"]) for i, s in enumerate(steps) if s["op"] == "show_layer"
                           and s["target"] != "engine_messages"]
                self.assertEqual([value for _, value in changes], [shown, not shown])
                self.assertTrue(all(steps[i]["target"] == target for i, _ in changes))
                self.assertLess(changes[0][0], ops.index("record_begin"))
                self.assertGreater(changes[1][0], ops.index("record_end"))
                self.assertFalse(any(s["flag"] for s in steps if s["op"] == "force_clock"))

    def test_cli_never_launches_on_preview_or_bad_input(self):
        with patch.object(motion.capture, "launch") as launch, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(motion.main(["--dry-run", "--routes", "all"]), 0)
            self.assertEqual(len(output.getvalue().splitlines()), len(motion.ROUTES) * 2)
            self.assertNotIn("-PlaytestAsyncPng", output.getvalue())
            self.assertEqual(motion.main(["--dry-run", "--stage-a", "--async-png"]), 0)
            self.assertEqual(output.getvalue().count("-PlaytestAsyncPng"), 8)
            for args in (["--condition", "rain-figure"], ["--routes", "gate,gate"], ["--routes", "../bad"],
                         ["--stage-a", "--condition", "rain"], ["--stage-a", "--fixed-ev", "1"],
                         ["--fixed-ev", "nan"], ["--fixed-ev", "-11"], ["--fixed-ev", "21"]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    motion.main(args)
            launch.assert_not_called()

    def test_stage_a_pairs_return_paths_on_both_presets(self):
        with patch.object(motion, "take") as take:
            self.assertEqual(motion.main(["--stage-a"]), 0)
            self.assertEqual([c.args for c in take.call_args_list],
                             [(route, preset, condition, False) for preset in ("epic", "low")
                              for route in ("axis", "gate") for condition in ("noon-nohaze", "noon")])
            self.assertTrue(all(c.kwargs["extra"] == FORM_FLAGS for c in take.call_args_list))
            for flags, expected in (([], []), (["--neutral"], ["-MurimNeutral"]),
                                    (["--fixed-ev", "-2.91"], ["-MurimFixedEV=-2.910000"])):
                take.reset_mock()
                self.assertEqual(motion.main(["--preset", "low", "--routes", "hall", *flags]), 0)
                take.assert_called_once_with("hall", "low", "rain", False, extra=expected, async_png=False,
                                             diagnostic=False, packaged=False)

    def test_package_is_locked_across_routes_and_presets(self):
        with patch.object(motion.package, "Lock") as lock, patch.object(motion, "take") as take:
            def check_locked(*args, **kwargs):
                lock.return_value.__enter__.assert_called_once()
                lock.return_value.__exit__.assert_not_called()

            take.side_effect = check_locked
            self.assertEqual(motion.main(["--packaged", "--routes", "hall,axis"]), 0)
            self.assertEqual(take.call_count, 4)
            lock.assert_called_once()
            lock.return_value.__exit__.assert_called_once()

    def test_packaged_walk_preview_is_offline_and_requires_city_routes(self):
        with patch.object(motion.package, "Lock") as lock, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(motion.main(["--packaged", "--dry-run", "--routes", "hall,port-moving"]), 0)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                motion.main(["--packaged", "--routes", "water"])
            lock.assert_not_called()

    def test_stage_a_launch_keeps_diagnostics_separate(self):
        # Stop at the mocked launch. No engine output is generated.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = root / "motion" / "XM-axis-low-previous" / "manifest.json"
            baseline.parent.mkdir(parents=True)
            baseline.write_bytes(b"previous take")
            with patch.multiple(motion.capture, ROOT=root, SHOTS=root, map_is_inspected=lambda: True,
                                build_facts=lambda: dict(dict.fromkeys(motion.audit.BUILD_KEYS, "fixture"), dirty=False)), \
                    patch.object(motion.capture, "launch", return_value=1) as launch, \
                    patch.object(motion.shutil, "disk_usage", return_value=SimpleNamespace(free=2**40)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(motion.main(["--stage-a", "--routes", "axis", "--preset", "low"]), 1)
            self.assertEqual(baseline.read_bytes(), b"previous take")
            folder = next((root / "motion" / "diagnostics").glob("XMD-axis-low-*"))
            session = motion.read(folder / "session.json")
            plan = motion.read(folder / "script.json")
            self.assertEqual(session["arguments"], launch.call_args.args[0])
            self.assertIn("-PlaytestFrameMetadata", session["arguments"])
            self.assertNotIn("-PlaytestAsyncPng", session["arguments"])
            self.assertEqual(session["arguments"][-2:], FORM_FLAGS)
            self.assertEqual(plan["viewFlags"], FORM_FLAGS)
            self.assertEqual(plan["condition"], "noon-nohaze")
            self.assertFalse((folder / "manifest.json").exists())

    def test_an_uncommitted_build_is_refused_or_labelled(self):
        for flags, code, evidence in (([], 1, None), (["--diagnostic"], 1, "diagnostic")):
            with self.subTest(flags), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.multiple(motion.capture, ROOT=root, SHOTS=root, map_is_inspected=lambda: True,
                                    build_facts=lambda: dict(dict.fromkeys(motion.audit.BUILD_KEYS, "x"), dirty=True)), \
                        patch.object(motion.capture, "launch", return_value=1) as launch, \
                        patch.object(motion.shutil, "disk_usage", return_value=SimpleNamespace(free=2**40)), \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
                    self.assertEqual(motion.main(["--routes", "axis", "--preset", "low", *flags]), code)
                self.assertEqual(launch.called, bool(flags))
                sessions = [motion.read(p) for p in root.rglob("session.json")]
                self.assertEqual([s["evidence"] for s in sessions], [evidence] if evidence else [])
                self.assertEqual("uncommitted" in said.getvalue(), not flags)

    def test_async_png_is_recorded_without_changing_view_or_take_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(motion.capture, ROOT=root, SHOTS=root, map_is_inspected=lambda: True,
                                build_facts=lambda: dict(dict.fromkeys(motion.audit.BUILD_KEYS, "fixture"), dirty=False)), \
                    patch.object(motion.capture, "launch", return_value=1) as launch, \
                    patch.object(motion.shutil, "disk_usage", return_value=SimpleNamespace(free=2**40)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(motion.main(["--async-png", "--routes", "axis", "--preset", "low"]), 1)
            folder = next((root / "motion").glob("XM-axis-low-*"))
            session = motion.read(folder / "session.json")
            self.assertEqual(session["arguments"], launch.call_args.args[0])
            self.assertEqual(session["arguments"].count("-PlaytestFrameMetadata"), 1)
            self.assertEqual(session["arguments"].count("-PlaytestAsyncPng"), 1)
            self.assertNotIn("viewFlags", motion.read(folder / "script.json"))
            self.assertFalse((folder / "manifest.json").exists())

    def test_water_pairs_stand_and_travel_with_one_bearing_and_never_join_all(self):
        self.assertTrue(motion.WATER.keys().isdisjoint(motion.ROUTES))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(motion.main(["--dry-run", "--routes", "water", "--condition", "rain", "--preset", "low"]), 0)
        self.assertEqual(len(out.getvalue().splitlines()), 4)
        for place in ("port", "valley"):
            still, moving = (motion.script(f"{place}-{kind}", "low", "noon", "stem") for kind in ("still", "moving"))
            for plan in (still, moving):
                self.assertEqual(plan["map"], motion.VALLEY_MAP if place == "valley" else motion.capture.MAP)
            bearings = [next((s["yaw"], s["pitch"]) for s in p["steps"] if s["op"] == "set_camera_pose") for p in (still, moving)]
            self.assertEqual(*bearings)
            self.assertFalse([s for s in still["steps"] if s["op"] == "follow_route"])
            begin = next(i for i, s in enumerate(still["steps"]) if s["op"] == "record_begin")
            self.assertEqual(still["steps"][begin + 1], {"op": "wait_frames", "frames": 12 * motion.FPS})
            self.assertEqual(still["steps"][begin]["maxFrames"], 12 * motion.FPS)
            leg, = [s for s in moving["steps"] if s["op"] == "follow_route"]
            start = next(s for s in moving["steps"] if s["op"] == "set_camera_pose")
            travel = math.dist([start[k] for k in "xyz"], leg["waypointsCm"][-2])
            self.assertGreaterEqual(travel / motion.WALK_SPEED, 12)
            self.assertTrue(leg["flag"])

    def test_valley_camera_stays_inside_the_bounds_that_clamp_it_and_above_the_bank(self):
        import numpy as np
        from PIL import Image
        bounds = motion.read(motion.capture.ROOT / "Content/Data/ShuangjinBounds.json")
        with Image.open(motion.capture.ROOT / "Staging/Terrain/T_HomeValley_H16.png") as image:
            # Row is y + 1260 m, column x + 1260 m, 128 units to the metre around 32768.
            box = image.crop((1260 - 260, 1260 + 100, 1260 - 200, 1260 + 140))
            ground = (np.asarray(box).astype(float) - 32768) / 128
        (x0, y0, eye), (x1, y1, last) = motion.VALLEY_PATH
        self.assertEqual(eye, last)
        for i in range(21):
            x, y = x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * i / 20
            self.assertTrue(bounds["playableMinXCm"] < 100 * x < bounds["playableMaxXCm"]
                            and bounds["playableMinYCm"] < 100 * y < bounds["playableMaxYCm"])
            height = ground[round(y) - 100, round(x) + 260]
            self.assertTrue(4.04 < height and 1.2 < eye - height < 2.2, (x, y, height))

    def test_paired_stage_a_scripts_only_toggle_fog(self):
        for name in ("axis", "gate"):
            for preset in ("low", "epic"):
                off = motion.script(name, preset, "noon-nohaze", "test", extra=FORM_FLAGS)
                on = motion.script(name, preset, "noon", "test", extra=FORM_FLAGS)
                for shown in (False, True):
                    off["steps"].remove(dict(op="show_layer", target="fog", flag=shown))
                off["condition"] = "noon"
                self.assertEqual(off, on)


class FrameEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        preset = patch.dict(motion.capture.PRESETS, {"low": ("Low", 16, 9)})
        preset.start()
        self.addCleanup(preset.stop)
        self.plan = {"id": "take", "condition": "noon", "evidence": ["take.clip.json", "out.json"], "steps": [
            {"op": "set_camera_pose", "x": 0, "y": 0, "z": 160, "yaw": 0, "pitch": 0}, {"op": "record_begin"},
            {"op": "wait_frames", "frames": 1},
            {"op": "follow_route", "routeId": "out", "output": "out.json", "waypointsCm": [[50, 0, 160]]},
            {"op": "wait_frames", "frames": 1}, {"op": "record_end"}]}
        self.clip = {"runId": "take", "clipStem": "take", "fps": 30, "frameCount": 3,
                     "qualityPreset": "Low", "backbufferWidth": 16, "backbufferHeight": 9,
                     "frames": [{"frameIndex": i, "ptsSec": i / 30, "tickInDay": 21608 + i, "paused": False}
                                for i in range(3)]}
        self.trace = {"runId": "take", "routeId": "out", "completed": True, "sampleCount": 1,
                      "samples": [{"posCm": [6, 0, 160], "yawDeg": 3, "pitchDeg": -1,
                                   "frameIndex": 0, "blockingHit": False}]}
        motion.capture.write(self.folder / "take.clip.json", self.clip)
        motion.capture.write(self.folder / "out.json", self.trace)
        self.frames = self.folder / "take_frames"
        self.frames.mkdir()
        sky = dict(state="Clear", currentState="Clear", targetState="Clear", blendAlpha=1, rain=0, snow=0, mist=.05,
                   windX=0, windY=1, windTime=5, windStrength=.5, windGustStrength=.2, morningMistWeight=0,
                   blendTicks=0, holdTicksRemaining=1)
        environment = dict(weather=sky, wetness=0, puddle=0, lampWeight=0, weatherHistoryTruncated=False,
                           weatherHistory=[dict(frameId=1, tickInDay=21600, simWetness=0, simPuddle=0,
                                                currentState="Clear", targetState="Clear", forcedWeather=True)],
                           sunSimDeg=90, sunRenderedDeg=90, sunLux=7, sunSimDirection=[0, 0, 1],
                           sunRenderedDirection=[0, 0, 1], ev100=0,
                           adaptation=dict(method=1, enabled=True, minBrightness=-2, maxBrightness=4, bias=0,
                                           exposure=1, luminanceMax=1),
                           overrides=dict(forcedWeather=True, fog=True, scaleFigure=False, engineMessages=False,
                                          pointLights=True, spotLights=True, directionalLights=True))
        for index in range(3):
            path = self.frames / f"frame_{index:06d}.png"
            image = Image.new("RGB", (16, 9), (30, 60, 90))
            image.putpixel((index, 0), (255, 0, 0))
            image.save(path)
            self.meta = {"checkId": "take", "runId": "take", "frameIndex": index, "filename": path.name,
                         "seed": "20260101", "effectivePreset": "Low", "frameId": index + 100, "packaged": False,
                         "graphicsQualityPreset": "Low", "scalabilityLevel": 0, "renderScalePct": 100,
                         "observedViewportWidth": 16, "observedViewportHeight": 9,
                         "screenPercentageActual": 100, "observedBackbufferWidth": 16, "observedBackbufferHeight": 9,
                         "captureMethod": "offscreenViewport",
                         "actorPose": {"kind": "ghostCamera"}, "shoulderDistanceCm": None, "lensBlocked": False,
                         "cameraPose": {"posXCm": 0 if not index else 6, "posYCm": 0, "posZCm": 160, "fovDeg": 75,
                                        "eyeXCm": 0 if not index else 6, "eyeYCm": 0, "eyeZCm": 160,
                                        "yawDeg": 3 if index else 0, "pitchDeg": -1 if index else 0,
                                        "eyeYawDeg": 3 if index else 0, "eyePitchDeg": -1 if index else 0,
                                        "eyeRollDeg": 0},
                         "clock": dict(year=1, season=0, day=3, tickInDay=21608 + index, paused=False), **environment}
            motion.capture.write(path.with_suffix(".meta.json"), self.meta)

    def test_all_frames_and_sidecars_remain_hashed(self):
        records = motion.verify(self.folder, self.plan, "low")
        self.assertEqual(len(records), 3)
        for record in records:
            png = self.frames / record["file"]
            self.assertEqual(record["sha256"], motion.capture.digest(png))
            self.assertEqual(record["metadataSha256"], motion.capture.digest(png.with_suffix(".meta.json")))

    def test_both_hall_leaves_stay_open_during_the_recording(self):
        leaves = [dict(id=leaf, open=1, moving=False) for leaf in motion.capture.DOOR_IDS["SJ-04-open-court"]]
        for path in self.frames.glob("*.meta.json"):
            motion.capture.write(path, dict(motion.read(path), openDoors=leaves))
        self.assertEqual(len(motion.verify(self.folder, self.plan, "low", hall=True)), 3)
        middle = self.frames / "frame_000001.meta.json"
        for doors in (leaves[:1], [leaves[0], dict(leaves[1], moving=True)]):
            motion.capture.write(middle, dict(motion.read(middle), openDoors=doors))
            with self.assertRaisesRegex(ValueError, "wrong doors open"):
                motion.verify(self.folder, self.plan, "low", hall=True)

    def test_packaged_motion_checks_origin_and_method_on_every_frame(self):
        for path in self.frames.glob("*.meta.json"):
            motion.capture.write(path, dict(motion.read(path), packaged=True))
        self.assertEqual(len(motion.verify(self.folder, self.plan, "low", packaged=True)), 3)
        with self.assertRaisesRegex(ValueError, "wrong render settings"):
            motion.verify(self.folder, self.plan, "low")
        middle = self.frames / "frame_000001.meta.json"
        original = motion.read(middle)
        for mismatch in (dict(packaged=False), dict(captureMethod="sceneCapture"), dict(captureMethod="playerViewport")):
            motion.capture.write(middle, dict(original, **mismatch))
            with self.subTest(mismatch), self.assertRaisesRegex(ValueError, "wrong render settings at 1"):
                motion.verify(self.folder, self.plan, "low", packaged=True)

    def test_eye_must_follow_the_current_move_and_its_hold(self):
        # The route trace and ghost can both look correct while the viewport is one step behind.
        for index in (1, 2):
            path = self.frames / f"frame_{index:06d}.meta.json"
            original = motion.read(path)
            for key, stale in (("eyeXCm", 0), ("eyeYawDeg", 0), ("eyePitchDeg", 0), ("eyeRollDeg", 1)):
                changed = dict(original, cameraPose={**original["cameraPose"], key: stale})
                motion.capture.write(path, changed)
                with self.subTest(index=index, key=key), self.assertRaisesRegex(ValueError, f"drift at {index}"):
                    motion.verify(self.folder, self.plan, "low")
            motion.capture.write(path, original)

    def test_angles_follow_the_trace_across_yaw_wrap(self):
        for index in (1, 2):
            path = self.frames / f"frame_{index:06d}.meta.json"
            meta = motion.read(path)
            meta["cameraPose"]["eyeYawDeg"] -= 360
            motion.capture.write(path, meta)
        motion.verify(self.folder, self.plan, "low")
        self.trace["samples"][0]["yawDeg"] = 6
        motion.capture.write(self.folder / "out.json", self.trace)
        with self.assertRaisesRegex(ValueError, "yawDeg drift"):
            motion.verify(self.folder, self.plan, "low")

    def test_neutral_recording_requires_same_frame_application_on_every_frame(self):
        self.plan.update(condition="noon-nohaze", viewFlags=FORM_FLAGS)
        for path in self.frames.glob("*.meta.json"):
            meta = motion.read(path)
            meta["overrides"]["fog"] = False
            meta["diagnostics"] = dict(appliedFrameId=meta["frameId"], fixedApplied=True, fixedEV100=0,
                                       neutralRequested=True, neutralApplied=True, mistHidden=True)
            motion.capture.write(path, meta)
        frames = motion.verify(self.folder, self.plan, "low")
        self.assertEqual([r["diagnostics"]["appliedFrameId"] for r in frames], [100, 101, 102])
        self.assertEqual([r["ev100"] for r in frames], [0, 0, 0])
        path = self.frames / "frame_000001.meta.json"
        original = motion.read(path)
        for key, wrong in (("appliedFrameId", 100), ("fixedApplied", False), ("fixedEV100", .2),
                           ("neutralRequested", False), ("neutralApplied", False), ("mistHidden", False)):
            changed = dict(original, diagnostics={**original["diagnostics"], key: wrong})
            motion.capture.write(path, changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                motion.verify(self.folder, self.plan, "low")
        changed = dict(original, ev100=.05, adaptation=dict(original["adaptation"], exposure=2**-.05))
        motion.capture.write(path, changed)
        with self.assertRaisesRegex(ValueError, "measured exposure"):
            motion.verify(self.folder, self.plan, "low")
        del original["diagnostics"]
        motion.capture.write(path, original)
        with self.assertRaisesRegex(ValueError, "missing diagnostic"):
            motion.verify(self.folder, self.plan, "low")

    def test_bad_frame_evidence_blocks_the_take(self):
        last = self.frames / "frame_000002.meta.json"
        for key, value in (("runId", "earlier"), ("frameId", 101), ("frameIndex", 0), ("effectivePreset", "Epic"),
                           ("captureMethod", "sceneCapture"), ("screenPercentageActual", 50)):
            motion.capture.write(last, {**self.meta, key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                motion.verify(self.folder, self.plan, "low")
        last.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            motion.verify(self.folder, self.plan, "low")

    def test_black_or_rescaled_frame_is_rejected(self):
        for size, expected in (((16, 9), "black"), ((12, 7), "native")):
            Image.new("RGB", size).save(self.frames / "frame_000001.png")
            with self.assertRaisesRegex(ValueError, expected):
                motion.verify(self.folder, self.plan, "low")

    def test_weather_layer_and_time_must_match_the_plan(self):
        frame = self.clip["frames"][-1]
        for condition in ("noon-nohaze", "dawn", "rainnoon"):
            with self.subTest(condition=condition), self.assertRaises(ValueError):
                motion.check_environment(self.meta, condition, frame)
        # Request in the final tick, callback on the next simulated day.
        self.meta["clock"].update(day=4, tickInDay=0)
        self.meta["lampWeight"] = 1
        motion.check_environment(self.meta, "night", dict(frameIndex=4040, tickInDay=43199, paused=False))

    def test_forced_lamps_change_both_measured_weights_but_keep_the_noon_schedule(self):
        frame = self.clip["frames"][-1]
        flags = self.meta["overrides"]
        flags.update(lampEmissionWeight=1, lampSpillWeight=1, hallLampVisible=True, hallLampIntensity=62.4,
                     bloom=True)
        motion.check_environment(self.meta, "noon-lampson", frame)
        flags.update(lampEmissionWeight=0, lampSpillWeight=0, hallLampVisible=False, hallLampIntensity=0)
        with self.assertRaisesRegex(ValueError, "lamp emission"):
            motion.check_environment(self.meta, "noon-lampson", frame)
        motion.check_environment(self.meta, "noon", frame)

    def test_short_clip_and_blocked_route_are_rejected(self):
        motion.capture.write(self.folder / "take.clip.json", {**self.clip, "frameCount": 2})
        with self.assertRaisesRegex(ValueError, "truncated"):
            motion.timeline(self.folder, self.plan, "low")
        motion.capture.write(self.folder / "out.json", {**self.trace, "completed": False})
        with self.assertRaisesRegex(ValueError, "incomplete"):
            motion.timeline(self.folder, self.plan, "low")


if __name__ == "__main__":
    unittest.main()
