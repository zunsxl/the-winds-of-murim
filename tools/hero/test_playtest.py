"""The scripts fit the loader and the runner never turns missing evidence into a pass."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from tools.hero import playtest, rules, scripts
from tools.hero.test_rules import make

HOOK = Path(__file__).resolve().parents[2] / "Source/MurimGame/Private/Automation"
KNOWN = set(re.findall(r'TEXT\("(\w+)"\)', (HOOK / "MurimPlaytestHookSubsystem.cpp").read_text(encoding="utf-8")
                       + (HOOK / "MurimHeroPlaytest.cpp").read_text(encoding="utf-8")))


class Scripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made = scripts.make()

    def test_committed_scripts_are_the_ones_made_here(self):
        for name, data in self.made.items():
            path = scripts.FOLDER / f"{name}.json"
            self.assertEqual(path.read_text(encoding="utf-8"), scripts.text(data), name)
        self.assertEqual({p.stem for p in scripts.FOLDER.glob("PT-*.json")}, set(self.made))

    def test_every_check_has_a_script_a_log_and_a_rule(self):
        self.assertEqual({name[:5] for name in self.made}, set(playtest.CHECKS))
        for name, data in self.made.items():
            self.assertLess(len(scripts.text(data)), 65000, name)
            self.assertEqual(data["playMode"], "hero")
            logs = [s["output"] for s in data["steps"] if s["op"] == "hero_log_begin"]
            self.assertEqual(len(logs), len(set(logs)), name)
            self.assertEqual(len(logs), sum(s["op"] == "hero_log_end" for s in data["steps"]), name)
            for check in (*data["checks"], *data.get("across", ())):
                self.assertIn(check["log"], logs)
                self.assertIn(check["rule"], {**rules.RULES, **rules.ACROSS})
            for step in data["steps"]:
                self.assertIn(step["op"], KNOWN, name)
                self.assertLessEqual(len(step.get("waypointsCm", ())), 256)

    def test_every_registered_route_is_walked_both_ways(self):
        walked = {c["log"] for name, data in self.made.items() if name.startswith("PT-39-routes") for c in data["checks"]}
        for name in scripts.City().routes:
            self.assertLessEqual({f"PT-39-{name}-out.json", f"PT-39-{name}-back.json"}, walked)

    def test_she_is_only_put_down_on_clear_ground(self):
        """Paving and floors, never a prop. The first 2 m picture stood on a stool."""
        ground = scripts.City().ground
        for name, data in self.made.items():
            for step in data["steps"]:
                if step["op"] == "hero_place":
                    gap, mesh = ground.nearest((step["x"], step["y"], step["z"]))
                    self.assertGreaterEqual(gap, 38, f"{name} at {step['x']}, {step['y']}, {step['z']} beside {mesh}")

    def test_baseline_time_steps(self):
        for name, data in self.made.items():
            wanted = {"PT-49": [60], "PT-51": [30]}.get(name[:5], [30, 60, 120])
            self.assertEqual(data["fps"], wanted, name)


class Judging(unittest.TestCase):
    def test_a_picture_taken_too_early_is_no_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.png"
            self.assertEqual(playtest.picture_fault(path), "no picture")
            path.write_bytes(b"png")
            self.assertIn("no record", playtest.picture_fault(path))
            good = {"stillCompiling": 0, "setupFault": "", "grounded": True}
            for change, fault in (({}, ""), ({"stillCompiling": 7}, "NOT READY: 7"), ({"grounded": False}, "not standing"),
                                  ({"setupFault": "set-up fault: x"}, "set-up fault")):
                path.with_suffix(".meta.json").write_text(json.dumps({"hero": {**good, **change}}), encoding="utf-8")
                found = playtest.picture_fault(path)
                self.assertTrue(found.startswith(fault) if fault != "not standing" else fault in found, found)
                self.assertEqual(bool(found), bool(fault))

    script = {"id": "PT-43", "fps": [30, 60], "evidence": ["a.json"], "checks": [{"rule": "limit", "log": "a.json",
                                                                               "params": {}}]}

    def test_missing_wrong_and_good_logs(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            self.assertEqual({r["status"] for r in playtest.judge([self.script], [30, 60], target)}, {rules.BLOCKED})
            for fps in (30, 60):
                (target / str(fps)).mkdir()
                (target / str(fps) / "a.json").write_text(json.dumps(make(2, 60).data), encoding="utf-8")
            rows = playtest.judge([self.script], [30, 60], target)
            self.assertEqual([r["status"] for r in rows], [rules.BLOCKED, rules.PASS])  # the first ran at the wrong step

    def play(self, folder, crash_on=(), build=None, starts=None):
        """A stand-in for the game: plays the batch in order and dies at a script it is told to die on."""
        game, target = Path(folder), Path(folder) / "results"
        target.mkdir(exist_ok=True)
        captures = game / "Saved/PlaytestCaptures"
        captures.mkdir(parents=True, exist_ok=True)
        scripts_ = [{**self.script, "id": f"PT-4{i}", "evidence": [f"{i}.json"], "resolution": [1280, 720],
                     "headless": False, "fps": [60]} for i in range(4)]

        def starter(args, name):
            batch, run_id = args[0].partition("=")[2], args[2].partition("=")[2]
            played = []
            for path in json.loads((game / batch).read_text(encoding="utf-8"))["scripts"]:
                script = json.loads((game / path).read_text(encoding="utf-8"))
                played.append(script["id"])
                if script["id"] in crash_on:
                    break
                data = {**make(2, 60).data, "runId": run_id}
                (captures / script["evidence"][0]).write_text(json.dumps(data), encoding="utf-8")
            if starts is not None:
                starts.append(played)
            log = game / name
            log.write_text(f"Load map complete {playtest.MAP}\n", encoding="utf-8")
            return log
        progress = playtest.Progress(target, build or {"b": 1})
        with contextlib.redirect_stdout(io.StringIO()):
            playtest.play_all(game, scripts_, [60], progress, starter)
        return progress

    def test_a_crash_does_not_stop_the_rest(self):
        with tempfile.TemporaryDirectory() as folder:
            starts = []
            done = self.play(folder, crash_on=("PT-41",), starts=starts).data["done"]
            self.assertEqual(starts, [["PT-40", "PT-41"], ["PT-42", "PT-43"]])
            self.assertEqual(set(done), {"PT-40@60", "PT-42@60", "PT-43@60"})

    def test_the_same_command_goes_on_where_it_stopped(self):
        with tempfile.TemporaryDirectory() as folder:
            self.play(folder, crash_on=("PT-41",))
            starts = []
            self.play(folder, starts=starts)
            self.assertEqual(starts, [["PT-41"]])
            self.play(folder, build={"b": 2}, starts=starts)  # another build proves nothing about this one
            self.assertEqual(starts[1], ["PT-40", "PT-41", "PT-42", "PT-43"])

    def test_logs_of_an_interrupted_runner_are_kept_and_leftovers_are_not(self):
        with tempfile.TemporaryDirectory() as folder:
            game, target = Path(folder), Path(folder) / "results"
            captures = game / "Saved/PlaytestCaptures"
            captures.mkdir(parents=True)
            target.mkdir()
            progress = playtest.Progress(target, {"b": 1})
            progress.data["started"] = {"fps": 60, "runId": "now", "stamps": {"A": "1", "B": "2"}, "scripts": [
                {"id": "A", "evidence": ["a.json"]}, {"id": "B", "evidence": ["b.json"]}]}
            progress.save()
            for name, run in (("a.json", "now"), ("b.json", "before")):
                (captures / name).write_text(json.dumps({**make(1).data, "runId": run}), encoding="utf-8")
            self.assertEqual(playtest.Progress(target, {"b": 1}).collect(game), ["A"])

    def test_report_names_failures_and_deferrals(self):
        rows = [{"id": "PT-36", "check": "x", "fps": 30, "status": rules.FAIL, "what": "jog speed", "frame": 4, "time": 0.1}]
        text = playtest.report(rows, ["30: fault"], {})
        for part in ("jog speed", "4 at 0.1 s", "30: fault", "Evade near a wall", "Lock"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
