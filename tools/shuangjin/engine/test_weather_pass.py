"""Offline tests. No editor launches or changes to the capture folders."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import weather_pass as weather


class ShowerPass(unittest.TestCase):
    def test_one_camera_and_no_weather_or_clock_override(self):
        for preset, size in (("low", [1920, 1080]), ("epic", [2560, 1440])):
            plan = weather.script(preset, "SJ-05-ridge", "test")
            self.assertEqual(plan["resolution"], size)
            self.assertEqual(plan["kind"], "Measure")
            self.assertLess(len(json.dumps(plan)), 65536)
            ops = [s["op"] for s in plan["steps"]]
            self.assertEqual(ops.count("start_session"), 1)
            self.assertEqual(ops.count("set_camera_pose"), 1)
            self.assertFalse({"force_clock", "force_weather", "pass_time", "toggle_pause"}.intersection(ops))
            visible = True
            ticks, actual = 0, []
            for step in plan["steps"]:
                if step["op"] == "advance_ticks":
                    self.assertGreater(step["ticks"], 0)
                    ticks += step["ticks"]
                if step["op"] == "show_layer" and step["target"] == "weather_sprites":
                    visible = step["flag"]
                if step["op"] == "capture_screenshot":
                    actual.append((step["output"], ticks, visible))
            self.assertEqual(actual, [(f"test-{key}.png", skip, key != "nostreaks") for key, skip, _ in weather.STOPS])
            self.assertEqual(plan["evidence"], [item[0] for item in actual])

    def test_cli_dry_run(self):
        with patch.object(weather.capture, "launch") as launch, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(weather.main(["--dry-run", "--view", "SJ-05-street"]), 0)
            self.assertEqual(len(out.getvalue().splitlines()), 2)
            launch.assert_not_called()

    def test_an_uncommitted_build_is_refused_or_labelled(self):
        for flags, status in (([], None), (["--diagnostic"], "DIAGNOSTIC")):
            with self.subTest(flags), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)

                def launch(args, name, env, success):
                    for shot in weather.script("low", "SJ-05-ridge", args[3].split("=")[1])["evidence"]:
                        (root / shot).write_bytes(b"")
                        (root / shot).with_suffix(".meta.json").write_text("{}", encoding="utf-8")
                    return 0

                with patch.multiple(weather.capture, ROOT=root, SHOTS=root, HOOK_OUT=root, map_is_inspected=lambda: True,
                                    launch=launch,
                                    build_facts=lambda: dict(dict.fromkeys(weather.audit.BUILD_KEYS, "x"), dirty=True)), \
                        patch.object(weather, "inspect"), contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()) as said:
                    self.assertEqual(weather.main(["--preset", "low", *flags]), 0 if flags else 1, said.getvalue())
                reports = [json.loads(p.read_text(encoding="utf-8")) for p in root.rglob("report.json")]
                self.assertEqual([(r["status"], r["evidence"]) for r in reports], [(status, "diagnostic")] if status else [])
                self.assertEqual("uncommitted" in said.getvalue(), not flags)

    def test_spring_schedule_with_current_game_data(self):
        """Trace the first four MurimRng draws and both transitions against WeatherConfig."""
        config = json.loads((weather.capture.ROOT / "Content/Data/WeatherConfig.json").read_text(encoding="utf-8"))
        mask = (1 << 64) - 1
        state = weather.SEED

        def draw():
            nonlocal state
            state = (state + 0x9E3779B97F4A7C15) & mask
            z = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & mask
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
            return z ^ (z >> 31)

        def transition(previous):
            roll = (draw() >> 11) / (1 << 53)
            cumulative = 0
            for index, probability in enumerate(config["markovTransitions"][0][previous]):
                cumulative += probability
                if roll < cumulative:
                    hold = config["minHoldTicks"] + draw() % (1 + config["maxHoldTicks"] - config["minHoldTicks"])
                    return index, hold
            self.fail("invalid transition probabilities")

        rain, soak = transition(0)
        clear, dry = transition(rain)
        self.assertEqual((rain, clear), (2, 0))
        blend = config["weatherBlendTicks"]
        start = config["initialClearTicks"]
        end = start + blend + soak
        boundaries = [start, start + blend, end, end + blend, end + blend + dry]
        # Allow for extra shader warmup and capture waits. UE also advances
        # roughly two ticks per three render frames while it settles.
        for delay in (180, 420):
            for i, (key, skip, phase) in enumerate(weather.STOPS):
                elapsed = skip + delay + i * 54
                self.assertEqual(sum(elapsed >= b for b in boundaries), phase, key)

    def test_unforced_onset_fails_on_prefill_or_bad_history(self):
        sky = dict(state="Rain", currentState="Clear", targetState="Rain", snow=0, rain=.2, blendAlpha=.2,
                   simWetness=.1, simPuddle=0, mist=.15, windStrength=.5, windGustStrength=.2,
                   morningMistWeight=0, windX=0, windY=1, windTime=13)
        history = [dict(frameId=i + 1, currentState=before, targetState=after, forcedWeather=False,
                        tickInDay=14400 + i * 7200, simWetness=0, simPuddle=0)
                   for i, (before, after) in enumerate(weather.STATES[:2])]
        sample = dict(weather=sky, weatherHistory=history, weatherHistoryTruncated=False, frameId=99,
                      wetness=.100000001, puddle=0,
                      overrides=dict(forcedWeather=False, precipitationSettled=False, rainHidden=False))
        weather.check_shower(sample, 1, "onset")
        for path, value in (("wetness", .92), ("puddle", .8), ("overrides.forcedWeather", True),
                            ("overrides.precipitationSettled", True), ("weatherHistoryTruncated", True),
                            ("weather.rain", 1), ("weather.targetState", "Clear"), ("overrides.rainHidden", True)):
            changed = copy.deepcopy(sample)
            keys = path.split(".")
            obj = changed if len(keys) == 1 else changed[keys[0]]
            obj[keys[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                weather.check_shower(changed, 1, "onset")
        sample["weatherHistory"][0]["forcedWeather"] = True
        with self.assertRaises(ValueError):
            weather.check_shower(sample, 1, "onset")

    def test_drying_order_and_distinct_images(self):
        wet = [0, .11, .34, .77, 1, 1, 1, 1, .84, .55, .23, 0, 0, 0]
        pool = [0, 0, .04, .32, .74, 1, 1, 1, 1, .92, .74, .48, .14, 0]
        rows = [dict(frameId=i, tick=i, sha256=str(i), history=weather.STATES[:phase + 1],
                     wetness=wet[i], puddle=pool[i]) for i, (_, _, phase) in enumerate(weather.STOPS)]
        weather.check_sequence(rows)
        for index, key, value in ((1, "puddle", 1), (6, "wetness", 0), (10, "puddle", 0), (13, "puddle", .2),
                                  (9, "history", []), (5, "sha256", "4"), (3, "frameId", 2)):
            changed = copy.deepcopy(rows)
            changed[index][key] = value
            with self.subTest(key=key, index=index), self.assertRaises(ValueError):
                weather.check_sequence(changed)


if __name__ == "__main__":
    unittest.main()
