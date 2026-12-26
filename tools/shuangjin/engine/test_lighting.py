"""Offline checks for the SJ-04 staff lift and matched lighting controls. No editor launches."""
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import capture, round as review


SHADOW = "SJ-04-shadow"
LIGHT = {"dawn": (13050, 0), "noon": (21600, 0), "rainnoon": (21600, 2)}
PRESETS = {"epic": ("Epic", [2560, 1440], "Capture"), "low": ("Low", [1920, 1080], "Measure")}
LIFTS = (0, 10, 100)
FIXED = ["-MurimFixedEV=0.000000"]
RAIN_FIXED = ["-MurimFixedEV=-2.910000"]
LAMP_VIEWS = ["SJ-03-centre", "SJ-04-south", "SJ-04-away", "SJ-05-street", "SJ-05-ridge"]
RAIN = ["rain", "rain-noemission", "rain-nolamps", "rain-nobloom"]
NOON = ["noon", "noon-lampson", "noon-nolamps"]


def diagnostic(lift=None, neutral=False):
    flags = {} if lift is None else {"staffLiftCm": lift, "staffBaseZCm": 1000.5 + lift}
    return {"frameId": 64, "ev100": 0.0, "overrides": dict(flags, fog=True),
            "diagnostics": {"fixedEV100": 0, "fixedApplied": True, "appliedFrameId": 64,
                            "neutralRequested": neutral, "neutralApplied": neutral, "mistHidden": False}}


def lamp_game(condition):
    emission, spill, bloom = {
        "rain": (.5, .5, True), "rain-noemission": (0, .5, True), "rain-nolamps": (.5, 0, True),
        "rain-nobloom": (.5, .5, False), "noon": (0, 0, True), "noon-lampson": (1, 1, True),
        "noon-nolamps": (0, 0, True),
    }[condition]
    game = diagnostic()
    rain = condition in RAIN
    game["ev100"] = game["diagnostics"]["fixedEV100"] = -2.91 if rain else 0
    game.update(clock={"paused": True, "tickInDay": 33300 if rain else 21600}, lampWeight=.5 if rain else 0)
    game["overrides"].update(lampEmissionWeight=emission, lampSpillWeight=spill, hallLampVisible=spill > 0,
                             hallLampIntensity=62.4 * spill, pointLights=True, spotLights=True,
                             directionalLights=True, fog=True, bloom=bloom, forcedWeather=True, scaleFigure=False)
    return game


class LightingTest(unittest.TestCase):
    def test_shadow_study_is_a_separate_pose(self):
        self.assertEqual(capture.select(SHADOW), [SHADOW])
        for group in ("all", "SJ-04"):
            self.assertNotIn(SHADOW, capture.select(group))
        for invalid in (["SJ-04-court"], [SHADOW, "SJ-04-hall"]):
            with self.assertRaises(ValueError):
                capture.steps_for(invalid, "noon-staff0", "epic")

    def test_staff_lift_is_the_only_change_and_resets_before_the_next_image(self):
        conditions = [f"{base}-staff{lift}" for base in LIGHT for lift in LIFTS]
        for preset, (label, size, kind) in PRESETS.items():
            plan = capture.script("shadow", [SHADOW], conditions, preset)
            self.assertEqual((plan["kind"], plan["resolution"]), (kind, size))
            self.assertLess(len(json.dumps(plan)), 65536)
            steps = plan["steps"]
            settings = [s for s in steps if s["op"] == "ui_set_graphics_preset"]
            self.assertEqual([(s["target"], s["renderScale"]) for s in settings], [(label, 100)])
            shots = [i for i, step in enumerate(steps) if step["op"] == "capture_screenshot"]
            self.assertEqual(plan["evidence"], [f"XC-{preset}-{SHADOW}__{c}.png" for c in conditions])
            self.assertEqual([steps[i]["output"] for i in shots], plan["evidence"])
            self.assertEqual(sum(s["op"] == "shadow_staff" for s in steps), 18)
            for condition, shot in zip(conditions, shots):
                base, _, lift = condition.partition("-staff")
                tick, weather = LIGHT[base]
                with self.subTest(preset=preset, condition=condition):
                    self.assertEqual(steps[shot + 1], {"op": "shadow_staff", "flag": False})
                    # The court is at +10 m, with a 1.6 m eye and the staff 3 m ahead.
                    start = steps[shot - 10:shot]
                    self.assertEqual(start[0], dict(op="force_clock", year=1, season=0, day=3,
                                                    tickInDay=tick, speed=1, flag=False))
                    self.assertEqual(start[1], dict(op="force_weather", speed=weather, flag=True))
                    self.assertEqual(start[2], dict(op="shadow_staff", flag=True, x=7150, y=-1600, z=1000,
                                                    yaw=75, speed=int(lift)))
                    self.assertEqual(start[3], dict(op="set_camera_pose", x=6850, y=-1600, z=1160,
                                                    yaw=0, pitch=-12.68))
                    self.assertEqual(start[4:], [dict(op="wait_frames", frames=capture.FIRST_SETTLE_FRAMES),
                                                 dict(op="wait_ready"), start[0],
                                                 dict(op="wait_frames", frames=capture.SETTLE_FRAMES),
                                                 start[0], dict(op="wait_frames", frames=12)])

    def test_layer_compare_matches_the_plain_shot_and_restores_the_layer(self):
        pairs = (("noon", "nohaze", "fog"), ("rain", "nostreaks", "weather_sprites"),
                 ("dawn", "nosun", "sun_and_moon"), ("rain", "nolamps", "lamp_spill"),
                 ("rain", "nobloom", "bloom"), ("rain", "noemission", "lamp_emission"),
                 ("noon", "lampson", "force_lamps"))
        for preset in PRESETS:
            for base, control, layer in pairs:
                with self.subTest(preset=preset, control=control):
                    name = f"{base}-{control}"
                    plain = capture.steps_for(["SJ-05-ridge"], base, preset)
                    trial = capture.steps_for(["SJ-05-ridge"], name, preset)
                    plain[-1] = dict(op="capture_screenshot", output=f"XC-{preset}-SJ-05-ridge__{name}.png")
                    enable = control == "lampson"
                    self.assertEqual(trial, [*plain[:2], dict(op="show_layer", target=layer, flag=enable),
                                             *plain[2:], dict(op="show_layer", target=layer, flag=not enable)])

    def test_low_ground_bounce_stays_dimmer_than_the_horizon(self):
        """Low lights soffits from below with lowBounce. Brighter than the horizon, it turns an arch inside out."""
        path = Path(__file__).resolve().parents[3] / "Content/Data/Crossings/Atmosphere.json"
        states = json.loads(path.read_text(encoding="utf-8"))["states"]
        for hour in ("day", "dawn", "dusk"):
            for sky in ("", ".mist", ".rain", ".snow"):
                with self.subTest(state=hour + sky):
                    air = {**states["base"], **states[hour], **states.get(hour + sky, {})}
                    self.assertIn("lowBounce", states[hour + sky])  # never the brighter built-in default
                    self.assertTrue(all(low < far for low, far in zip(air["lowBounce"], air["fogColor"])))

    def test_low_room_corrections_stay_in_the_hour_they_were_judged_in(self):
        """A weather block inherits its hour. Low room light tuned under a clear sky must not leak into rain or snow."""
        path = Path(__file__).resolve().parents[3] / "Content/Data/Crossings/Atmosphere.json"
        states = json.loads(path.read_text(encoding="utf-8"))["states"]
        keys = ("lowIndoorSky", "lowIndoorBias", "lowIndoorTint")
        self.assertFalse(set(keys) & set(states["base"]))
        for hour in ("day", "dawn", "dusk", "night"):
            for key in set(keys) & set(states[hour]):
                for sky in ("mist", "rain", "snow"):
                    with self.subTest(state=f"{hour}.{sky}", key=key):
                        self.assertIn(key, states[f"{hour}.{sky}"])
        for name, state in states.items():
            with self.subTest(state=name):
                air = {**states["base"], **states[name.partition(".")[0]], **state}
                self.assertLessEqual(air.get("lowIndoorBias", 0), air["indoorBias"])  # never brighter than Epic's own step
                red, green, blue = air.get("lowIndoorTint", (1, 1, 1))
                self.assertTrue(1 == red >= green >= blue > 0)  # timber takes blue out and adds no light

    def test_low_lamp_bounce_is_the_light_a_timber_room_gives_back(self):
        """Low adds it by hand where Lumen would on Epic. Lamps are the same in every weather, and dark where they are out."""
        path = Path(__file__).resolve().parents[3] / "Content/Data/Crossings/Atmosphere.json"
        states = json.loads(path.read_text(encoding="utf-8"))["states"]
        for name, state in states.items():
            with self.subTest(state=name):
                if name in ("dusk", "night"):
                    red, green, blue = state["lowLampBounce"]
                    self.assertTrue(.15 >= red >= green >= blue > 0)  # boards and plaster, two thirds lost at each bounce
                else:
                    self.assertNotIn("lowLampBounce", state)

    def test_review_commands_pair_both_presets_at_fixed_exposure(self):
        groups = {"form": ["noon-nohaze", "noon", "noon-figure"],
                  "shadows": [f"{base}-staff{lift}" for base in ("noon", "dawn", "rainnoon") for lift in LIFTS],
                  "lamps": RAIN}
        for name, expected in groups.items():
            runs = {}
            for command in review.STEPS[name]:
                with patch.object(sys, "argv", command), patch.object(capture, "map_is_inspected", return_value=True), \
                        patch.object(capture, "capture", return_value=0) as run:
                    self.assertEqual(capture.main(), 0)
                views, conditions, preset, flags = run.call_args.args
                runs.setdefault(preset, []).append((views, conditions, flags))
                self.assertEqual("-MurimNeutral" in flags, name == "form")
                self.assertEqual(sum(arg.startswith("-MurimFixedEV=") for arg in flags), 1)
                if name == "shadows":
                    self.assertEqual(views, [SHADOW])
            self.assertEqual(set(runs), set(PRESETS))
            self.assertEqual(runs["epic"], runs["low"])
            if name == "lamps":
                self.assertEqual(runs["epic"], [(LAMP_VIEWS, RAIN, RAIN_FIXED), (LAMP_VIEWS, NOON, FIXED)])
            self.assertTrue(any([c for c in conditions if c in expected] == expected
                                for _, conditions, _ in runs["epic"]), name)

    def test_lamp_round_audits_the_same_pairs_and_skips_adaptive_boards(self):
        with patch.object(sys, "argv", ["round.py", "--only", "lamps"]), \
                patch.object(review.subprocess, "run") as run, patch("sys.stdout", new_callable=io.StringIO):
            run.return_value.returncode = 0
            self.assertEqual(review.main(), 0)
            commands = [call.args[0][1:] for call in run.call_args_list]
            self.assertEqual(commands[:4], list(review.STEPS["lamps"]))
            self.assertEqual(len(commands), 6)
            for command, (conditions, ev) in zip(commands[4:], ((RAIN, "-2.91"), (NOON, "0"))):
                self.assertEqual(command[:-1], [review.ENGINE + "audit_evidence.py", "--views", ",".join(LAMP_VIEWS),
                                                "--conditions", ",".join(conditions), "--fixed-ev", ev, "--output"])
                self.assertTrue(command[-1].endswith("-" + conditions[0] + ".json"))
            result = review.subprocess.CompletedProcess
            run.side_effect = [result([], 0) for _ in range(4)] + [result([], 2)]
            self.assertEqual(review.main(), 1)

    def test_cli_passes_exposure_and_neutral_flags_only_when_requested(self):
        for extra, expected in (([], []), (["--fixed-ev", "0", "--neutral"], FIXED + ["-MurimNeutral"])):
            args = ["capture.py", "--views", SHADOW, "--conditions", "noon", "--preset", "low", *extra]
            with patch.object(sys, "argv", args), patch.object(capture, "map_is_inspected", return_value=True), \
                    patch.object(capture, "capture", return_value=0) as run:
                self.assertEqual(capture.main(), 0)
                run.assert_called_once_with([SHADOW], ["noon"], "low", expected)
        for invalid in ("nan", "inf", "20.1", "-10.1"):
            with patch.object(sys, "argv", ["capture.py", "--fixed-ev", invalid]), \
                    patch.object(capture, "map_is_inspected", return_value=True), \
                    patch.object(capture, "capture") as run, patch("sys.stderr", new_callable=io.StringIO):
                with self.assertRaises(SystemExit):
                    capture.main()
                run.assert_not_called()

    def test_staff_heights_share_one_measured_receiver(self):
        receivers = {}
        for base in LIGHT:
            for lift in LIFTS:
                capture.check_diagnostics(diagnostic(lift), f"{base}-staff{lift}", FIXED, receivers)
        for flags in (dict(staffLiftCm=10, staffBaseZCm=1011.5), dict(staffLiftCm=0, staffBaseZCm=1000.5),
                      dict(staffLiftCm=10, staffBaseZCm=float("nan")), dict(staffLiftCm=10), {}):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                game = dict(diagnostic(), overrides=dict(flags, fog=True))
                capture.check_diagnostics(game, "noon-staff10", FIXED, receivers)
        # Even the first measurement must be within the hook's 20 cm trace on either side of +10 m.
        for flags in (dict(staffLiftCm=False, staffBaseZCm=1000), dict(staffLiftCm=0, staffBaseZCm=1021),
                      dict(staffLiftCm=0, staffBaseZCm=979)):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                capture.check_diagnostics(dict(diagnostic(), overrides=dict(flags, fog=True)), "noon-staff0", FIXED, {})
        with self.assertRaises(ValueError):
            capture.check_diagnostics(diagnostic(0), "noon", FIXED, receivers)

    def test_fixed_and_neutral_captures_do_not_overwrite_the_adaptive_pair(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shots = root / "shots"
            raw = root / capture.shot_name(SHADOW, "noon", "low")

            def launch(args, log, env, success):
                output = root / "Saved/Crossings/logs" / log
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(f"Load map complete {capture.MAP}\n{success}\n", encoding="utf-8")
                neutral = "-MurimNeutral" in args
                game = diagnostic(neutral=neutral) if FIXED[0] in args else {}
                raw.write_bytes(b"neutral" if neutral else b"fixed" if game else b"adaptive")
                capture.write(raw.with_suffix(".meta.json"), game)
                return 0

            # test_recover covers actual PNG decoding. Only the hook and its PNG check are simulated here.
            with patch.multiple(capture, ROOT=root, HOOK_OUT=root, SHOTS=shots, launch=launch,
                                build_facts=lambda: {}, sheet=lambda *args: None), \
                    patch("recover.check_still"), patch("sys.stdout", new_callable=io.StringIO):
                for args in ([], FIXED, [*FIXED, "-MurimNeutral"]):
                    self.assertEqual(capture.capture([SHADOW], ["noon"], "low", args), 0)
            name = f"{SHADOW}__noon.png"
            self.assertEqual((shots / "low" / name).read_bytes(), b"adaptive")
            diagnostics = list((shots / "diagnostics").glob(f"*/low/{name}"))
            self.assertCountEqual([file.read_bytes() for file in diagnostics], [b"fixed", b"neutral"])

    def test_fixed_exposure_and_neutral_must_apply_to_the_same_frame(self):
        both = [*FIXED, "-MurimNeutral"]
        capture.check_diagnostics(diagnostic(neutral=True), "noon", both, {})
        neutral = diagnostic(neutral=True)
        neutral["diagnostics"].update(fixedApplied=False, fixedEV100=None)
        capture.check_diagnostics(neutral, "noon", ["-MurimNeutral"], {})
        capture.check_diagnostics({"overrides": {}}, "noon", [], {})
        for key, value in (("appliedFrameId", 63), ("fixedApplied", False),
                           ("fixedEV100", 0.3), ("neutralRequested", False), ("neutralApplied", False)):
            candidate = diagnostic(neutral=True)
            candidate["diagnostics"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                capture.check_diagnostics(candidate, "noon", both, {})
        for candidate, extra in ((diagnostic(), []), (dict(diagnostic(), ev100=0.2), FIXED),
                                 (dict(diagnostic(), diagnostics={}), FIXED),
                                 (dict(diagnostic(), overrides=None), FIXED),
                                 (dict(diagnostic(), diagnostics=None), FIXED)):
            with self.assertRaises(ValueError):
                capture.check_diagnostics(candidate, "noon", extra, {})

    def test_adaptive_fog_comparison_requires_mist_and_fog_to_change_and_restore_together(self):
        for condition, hidden in (("rain-nohaze", True), ("rain", False)):
            game = diagnostic()
            game["diagnostics"].update(fixedApplied=False, fixedEV100=None, mistHidden=hidden)
            game["overrides"]["fog"] = not hidden
            capture.check_diagnostics(game, condition, [], {})
            for change in ({"mistHidden": not hidden}, {"appliedFrameId": 63}, {"fixedApplied": True},
                           {"fixedEV100": 0}, {"neutralApplied": True}, {"neutralRequested": True}):
                with self.subTest(condition=condition, change=change), self.assertRaises(ValueError):
                    candidate = dict(game, diagnostics=dict(game["diagnostics"], **change))
                    capture.check_diagnostics(candidate, condition, [], {})
            for flags in ({}, {"fog": hidden}):
                with self.assertRaises(ValueError):
                    capture.check_diagnostics(dict(game, overrides=flags), condition, [], {})
            del game["diagnostics"]["mistHidden"]
            with self.assertRaises(ValueError):
                capture.check_diagnostics(game, condition, [], {})
        with self.assertRaises(ValueError):
            capture.check_diagnostics({"overrides": {"fog": False}}, "rain-nohaze", [], {})

    def test_hall_turn_retains_the_post_and_takes_the_lamp_offscreen(self):
        for group in ("all", "SJ-04"):
            self.assertNotIn("SJ-04-away", capture.select(group))
        near = capture.pose("SJ-04-south")
        away = capture.pose("SJ-04-away")
        self.assertEqual((*near[:3], near[4]), (*away[:3], away[4]))
        lights = capture.ROOT / "Staging/Crossings/Placements/lights_landmarks.json"
        rows = json.loads(lights.read_text(encoding="utf-8"))["rows"]
        lamp, = [row for row in rows if row["owner"] == "D4-02" and row["at"] == [8940, -980, 1300]]
        self.assertEqual((lamp["kind"], lamp["lumens"], lamp["shadow"]), ("Room", 260, True))
        post = (9070, -1010, 1224)  # striking post in arch/landmarks/hall.py, relative to the hall origin
        self.assertLess(math.dist(lamp["at"], post), lamp["radius"])

        def bearing(point):
            return math.degrees(math.atan2(point[1] - near[1], point[0] - near[0]))

        self.assertAlmostEqual(near[3], bearing(lamp["at"]), places=3)
        for pose in (near, away):
            self.assertLess(abs(bearing(post) - pose[3]), 37.5 - 2.5)
        self.assertGreater(bearing(lamp["at"]) - away[3], 37.5 + 1.5)

    def test_lamp_trials_hold_the_clock_only_for_the_settled_picture(self):
        for preset in PRESETS:
            for group, tick in ((RAIN, 33300), (NOON, 21600)):
                plan = capture.script("lamps", LAMP_VIEWS, group, preset)
                self.assertLess(len(json.dumps(plan)), 65536)
                steps = plan["steps"]
                shots = [i for i, step in enumerate(steps) if step["op"] == "capture_screenshot"]
                self.assertEqual([steps[i]["output"] for i in shots],
                                 [f"XC-{preset}-{v}__{c}.png" for c in group for v in LAMP_VIEWS])
                for i in shots:
                    clock = dict(op="force_clock", year=1, season=0, day=3, tickInDay=tick, speed=1)
                    self.assertEqual(steps[i-5:i], [dict(op="wait_ready"), dict(clock, flag=False),
                                                    dict(op="wait_frames", frames=capture.SETTLE_FRAMES), dict(clock, flag=True),
                                                    dict(op="wait_frames", frames=12)])
                    self.assertEqual(steps[i + 1], dict(clock, flag=False))
        # A split batch can contain just the original, so carry the hold across script boundaries.
        for frozen, expected in ((None, False), (capture.lamp_trials(RAIN), True)):
            steps = capture.script("anchor", ["SJ-04-away"], ["rain"], "low", frozen=frozen)["steps"]
            self.assertEqual(any(s["flag"] for s in steps if s["op"] == "force_clock"), expected)

    def test_lamp_trials_require_matching_time_schedule_and_independent_overrides(self):
        def validate(game, condition):
            flags = RAIN_FIXED if condition in RAIN else FIXED
            capture.check_diagnostics(game, condition, flags, {}, frozen={"rain", "noon"})

        for condition in RAIN + NOON:
            validate(lamp_game(condition), condition)
        for condition, field, value in (
                ("rain", "lampEmissionWeight", 0), ("rain-noemission", "lampEmissionWeight", .5),
                ("rain-noemission", "lampSpillWeight", 0), ("rain-nolamps", "lampEmissionWeight", 0),
                ("rain-nolamps", "hallLampVisible", True), ("rain-nolamps", "hallLampIntensity", 31.2),
                ("rain-nolamps", "pointLights", False), ("rain-nolamps", "spotLights", False),
                ("rain-nobloom", "bloom", True), ("rain-nobloom", "lampSpillWeight", .6),
                ("noon-lampson", "hallLampIntensity", 0), ("noon-lampson", "hallLampVisible", 1),
                ("noon-lampson", "lampEmissionWeight", 0), ("noon-nolamps", "lampSpillWeight", 1),
                ("noon", "bloom", False), ("noon", "directionalLights", False), ("rain", "fog", False)):
            game = lamp_game(condition)
            game["overrides"][field] = value
            with self.subTest(condition=condition, field=field), self.assertRaises(ValueError):
                validate(game, condition)
        for change in ({"clock": {"tickInDay": 33301, "paused": True}},
                       {"clock": {"tickInDay": 33300, "paused": False}}, {"lampWeight": .6}, {"lampWeight": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(lamp_game("rain"), **change), "rain")


if __name__ == "__main__":
    unittest.main()
