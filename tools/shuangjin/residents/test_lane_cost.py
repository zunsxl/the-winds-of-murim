"""Editor diagnostic fixtures. No game process or captured images required."""
import json
import unittest
from unittest.mock import Mock

from tools.shuangjin.residents import lane_cost as lane


class LaneCost(unittest.TestCase):
    def test_require_whole_city_and_confirm_the_extra_people(self):
        log = Mock()
        text = (f"Load map complete {lane.city.MAP}\nLogMurimGame: 24 residents stand in the city\n"
                "[Lane] active=27\nCrossings ready: shaders 0\nPlaytest script finished: PASS\n")
        log.read_text.return_value = text
        lane.check_launch(0, log, 27)
        with self.assertRaises(ValueError):
            lane.check_launch(0, log, 24)
        for mark in ("[Lane] active=27", "24 residents", "Crossings ready:", "PASS"):
            log.read_text.return_value = text.replace(mark, "")
            with self.subTest(mark=mark), self.assertRaises(ValueError):
                lane.check_launch(0, log, 27)

    def test_accept_only_native_still_from_the_same_session(self):
        raw = Mock()
        raw.name = "a.png"
        raw.stat.return_value.st_size = 20
        raw.read_bytes.return_value = b"frame"
        game = dict(lane.LIVE, runId="id", checkId="take", seed=str(lane.SEED), filename=raw.name, packaged=False,
                    captureMethod="offscreenViewport", hudHidden=True, lensBlocked=False, effectivePreset="Epic",
                    observedBackbufferWidth=2560, observedBackbufferHeight=1440, screenPercentageActual=100,
                    weather=dict(state="Clear", currentState="Clear", targetState="Clear"),
                    overrides=dict(forcedWeather=True), frameId=555, clock=dict(lane.clock(16200), paused=False),
                    cameraPose=dict(eyeXCm=1, eyeYCm=2, eyeZCm=3, eyeYawDeg=240, eyePitchDeg=-13, fovDeg=75))
        sidecar = raw.with_suffix.return_value.read_bytes
        args = (raw, "take", "id", "epic", (1, 2, 3, -120, -13), 9, True)
        sidecar.return_value = json.dumps(game).encode()
        self.assertEqual(lane.picture(*args)["frameId"], 555)
        for sequence, tick, frame in ((lane.CROSSING, 16193, 533), (lane.OPENING, 16198, 548),
                                      (lane.PICKUP, 16196, 542)):
            before = dict(clock=dict(lane.clock(tick), paused=False), frameId=frame)
            view = lane.picture(*args, previous=before, crossing=sequence)
            self.assertEqual(view["clock"]["tickInDay"], 16200)
            for change in (dict(frameId=554), dict(frameId=frame-1), dict(clock=dict(lane.clock(16130), paused=False))):
                with self.subTest(sequence=sequence, change=change), self.assertRaises(ValueError):
                    lane.picture(*args, previous=dict(before, **change), crossing=sequence)
        for change in (dict(lensBlocked=True), dict(runId="old"), dict(effectivePreset="High"),
                       dict(captureMethod="sceneCapture"), dict(seed="3"), dict(packaged=True)):
            sidecar.return_value = json.dumps(dict(game, **change)).encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                lane.picture(*args)

    def test_matching_launches_and_live_window(self):
        path = lane.city.ROOT / "Saved/Residents/lane/example.json"
        for preset, (label, width, height) in lane.city.PRESETS.items():
            live = lane.launch_args(path, preset, "id", False)
            self.assertEqual(live + ["-MurimNoLane"], lane.launch_args(path, preset, "id", True))
            for flag in ("-game", "-RenderOffscreen", "-ForceSeed=20260101", "-ExecCmds=r.VSync 0,t.MaxFPS 0",
                         f"-ResX={width}", f"-ResY={height}", "-Deterministic", "-fps=60"):
                self.assertIn(flag, live)
            plan = lane.script("take", preset, lane.CAMERA, [9], False)
            self.assertEqual(plan["resolution"], [width, height])
            steps = plan["steps"]
            ops = [s["op"] for s in steps]
            self.assertEqual(steps[ops.index("assert_graphics_state")]["expectedEffectivePreset"], label)
            self.assertLess(ops.index("start_session"), ops.index("set_camera_pose"))
            self.assertLess(ops.index("set_camera_pose"), ops.index("wait_ready"))
            self.assertLess(ops.index("wait_ready"), ops.index("perf_window_begin"))
            self.assertEqual(ops[ops.index("perf_window_begin"):],
                             ["perf_window_begin", "wait_seconds", "perf_window_end", "sample_telemetry",
                              "capture_screenshot", "quit_app"])
            self.assertFalse(any(s["flag"] for s in steps if s["op"] == "force_clock"))

    def test_stills_settle_across_midnight_and_skip_measurement(self):
        plan = lane.script("take", "low", lane.CAMERA, [0, 9, 23], True)
        steps = plan["steps"]
        self.assertEqual(len(set(plan["evidence"])), 3)
        self.assertFalse(any("perf_window" in s["op"] for s in steps))
        views = [i for i, step in enumerate(steps) if step["op"] == "capture_screenshot"]
        self.assertEqual(len(views), 3)
        for i, hour in zip(views, (0, 9, 23)):
            self.assertEqual(steps[i-2], dict(op="wait_frames", frames=360))
            self.assertEqual(steps[i-4], dict(op="force_clock", flag=False, **lane.clock(hour * 1800 - 120)))
        self.assertEqual(steps[views[0]-4]["day"], 2)

    def test_tour_cameras_and_personal_times_are_reproducible(self):
        hours, cameras = zip(*lane.TOUR)
        plan = lane.script("views", "low", lane.CAMERA, hours, True, tour=True)
        self.assertLessEqual(len(plan["evidence"]), 15)
        self.assertEqual(len(set(plan["evidence"])), len(lane.TOUR))
        poses = [tuple(s[key] for key in ("x", "y", "z", "yaw", "pitch"))
                 for s in plan["steps"] if s["op"] == "set_camera_pose"]
        self.assertEqual(poses[-len(cameras):], list(cameras))
        self.assertFalse(any(s["op"] == "perf_window_begin" for s in plan["steps"]))

    def test_use_only_rendered_wall_intervals_and_reject_partial_takes(self):
        window = dict(name="take", season=0, weather=0, wallFrameCount=720, viewportWidth=1920, viewportHeight=1080,
                      backbufferWidth=1920, backbufferHeight=1080, activeUpscalerRenderer="TSR",
                      screenPercentageActual=100, peakDrawCalls=300, wallDurationSec=9, meanWallFrameMs=12.5,
                      p50WallFrameMs=11, p95WallFrameMs=15, meanFrameMs=1000 / 60)
        data = dict(lane.LIVE, checkId="take", passed=True, weather=0, year=1, day=3, season=0, paused=False,
                    tickInDay=16440, cameraXCm=1, cameraYCm=2, cameraZCm=3, cameraYawDeg=240, cameraPitchDeg=-13,
                    windows=[window])
        args = ("take", "low", (1, 2, 3, -120, -13), 9)
        result = lane.timing(data, *args)
        self.assertEqual((result["fps"], result["meanMs"]), (80, 12.5))
        for change in (dict(paused=True), dict(sessionState="TitleScreen"), dict(cameraXCm=11), dict(day=1),
                       dict(tickInDay=16200), dict(windows=[]), dict(windows=[window, window])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lane.timing(dict(data, **change), *args)
        for change in (dict(wallFrameCount=719), dict(wallDurationSec=12), dict(backbufferWidth=2560),
                       dict(peakDrawCalls=0), dict(p95WallFrameMs=float("nan")), dict(screenPercentageActual=90)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lane.timing(dict(data, windows=[dict(window, **change)]), *args)

    def test_one_crossing_has_no_cuts_between_frames_and_requires_an_open_and_close(self):
        plan = lane.script("gate", "low", lane.GATE, [lane.DEPARTURE], True, crossing=lane.CROSSING)
        self.assertEqual(len(set(plan["evidence"])), 15)
        ops = [step["op"] for step in plan["steps"]]
        self.assertEqual(ops[ops.index("capture_screenshot") + 1:], ["wait_frames", "capture_screenshot"] * 14
                         + ["quit_app"])
        shut = dict(openDoors=[])
        wide = dict(openDoors=[dict(id="D5-21_Door_01", open=1)])
        other = dict(openDoors=[dict(id="wrong", open=1)])
        lane.check_crossing([shut, wide, shut])
        for views in ([shut, other, shut], [wide, shut], [shut, wide]):
            with self.subTest(views=views), self.assertRaises(ValueError):
                lane.check_crossing(views)

    def test_opening_needs_intermediate_states_in_order(self):
        def views(amounts):
            return [dict(openDoors=[dict(id="D5-21_Door_01", open=x)]) for x in amounts]
        lane.check_crossing(views([0, .1, .2, .4, .7, 1]), lane.OPENING)
        for amounts in ([0, 1], [0, .2, .4, .3, .7, 1], [0, .2, .3, .5, .7, .9]):
            with self.subTest(amounts=amounts), self.assertRaises(ValueError):
                lane.check_crossing(views(amounts), lane.OPENING)

    def test_pickup_covers_taking_the_pack_from_the_floor_before_leaving(self):
        first = dict(openDoors=[], clock=lane.clock(13086))
        last = dict(openDoors=[], clock=lane.clock(13146))
        lane.check_crossing([first, last], lane.PICKUP)
        for views in ([dict(first, clock=lane.clock(13091)), last],
                      [first, dict(last, clock=lane.clock(13140))],
                      [first, dict(last, openDoors=[dict(id="D5-21_Door_01", open=.5)])]):
            with self.subTest(views=views), self.assertRaises(ValueError):
                lane.check_crossing(views, lane.PICKUP)

    def test_door_measurement_starts_from_the_same_live_trip_as_the_sequence(self):
        for crossing, delay in ((None, lane.WINDOW_LEAD), (lane.PICKUP, -2.75),
                                (lane.CROSSING, 11.75), (lane.OPENING, 12.55)):
            plan = lane.script("test", "epic", lane.GATE, [lane.DEPARTURE], bool(crossing), crossing=crossing,
                               gate=not crossing)
            last_cut = max(i for i, s in enumerate(plan["steps"]) if s["op"] == "force_clock")
            self.assertEqual(plan["steps"][last_cut]["tickInDay"], 13020)
            self.assertEqual(plan["steps"][last_cut+2]["frames"], (lane.SETTLE + delay) * lane.HZ)
            self.assertEqual(plan["steps"][last_cut+4]["op"], "capture_screenshot" if crossing else "perf_window_begin")

    def test_reverse_order_keeps_sign_and_requires_synchronized_clocks(self):
        baseline = dict(fps=100, meanMs=10, p50Ms=9, p95Ms=13, endTick=16440)
        a = dict(mode="standing", timing=baseline)
        b = dict(mode="lane", timing=dict(baseline, fps=80, meanMs=12.5))
        delta = lane.compare([a, b, b, a])["meanDelta"]
        self.assertEqual((delta["fps"], delta["meanMs"]), (-20, 2.5))
        b["timing"]["endTick"] += 1
        with self.assertRaises(ValueError):
            lane.compare([a, b])
