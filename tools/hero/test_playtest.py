"""The scripts fit the loader and the runner never turns missing evidence into a pass."""
import contextlib
import io
import json
import math
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np

from tools.hero import measure, playtest, rules, scripts, survey
from tools.hero.test_rules import ROUTE, feet, flight, make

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

    def test_planted_feet_are_tried_on_everything_the_baseline_names(self):
        """Flat ground, a ramp and stairs, through 90 and 180 degree turns and every gait change."""
        checks = [(name, c["params"]) for name, data in self.made.items() for c in data["checks"] if c["rule"] == "foot_contact"]
        gaits = ("walk", "jog", "sprint")
        wanted = {("PT-38-flat", f"flat {g}") for g in gaits} | {("PT-38-flat", "gait changes")}
        wanted |= {("PT-38-slopes", f"{where} {way} {g}") for where in ("ramp", "stairs") for way in ("up", "down") for g in gaits}
        wanted |= {("PT-38-turns", f"{turn} degree turn {g}") for turn in (90, 180) for g in gaits}
        self.assertEqual({(name, params["subject"]) for name, params in checks}, wanted)
        self.assertTrue(all(params["gaits"] for _, params in checks))
        self.assertEqual({params["turned"] for name, params in checks if name == "PT-38-turns"}, {90, 180})
        steps = self.made["PT-38-flat"]["steps"]
        start = next(i for i, s in enumerate(steps) if s.get("output") == "PT-38-changes.json")
        order = [s["gait"] for s in steps[start:] if s["op"] == "hero_hold" and s["forward"]]
        self.assertEqual(len({(a, b) for a, b in zip(order, order[1:]) if a != b}), 6)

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
                    self.assertGreaterEqual(gap, measure.BODY_CM, f"{name} at {step['x']}, {step['y']}, {step['z']} beside {mesh}")

    def test_careful_starts_are_the_measured_ones(self):
        city = scripts.City()
        self.assertEqual(set(city.spots), set(scripts.candidates(city)))
        measured = {tuple(p) for spot in city.spots.values() for p in spot["points"]}
        for name, data in self.made.items():
            if name.startswith(("PT-39-obstacles", "PT-40", "PT-49")) or name == "PT-47-walls":
                for step in data["steps"]:
                    at = tuple(step.get(axis) for axis in "xyz")
                    porch = step["op"] == "hero_place" and name == "PT-47-walls" and math.dist(at[:2], city.through_door(scripts.ROOM)[1][:2]) < 201
                    if step["op"] == "hero_place" and at[2] != 1090.0 and not porch:  # 1090: the stops that open the hall
                        self.assertIn(at, measured, name)

    def test_she_is_under_way_before_she_meets_the_obstacle(self):
        """Reviewer: PT-39-crates_30_+60 started 75 cm from the middle of its crate and touched it at once. A snag counts
        0.35 s after the key, and by then a jog has covered 85.5 cm."""
        city = scripts.City()
        self.assertGreater(scripts.RUN_UP_CM, 380 * (0.25 / 2 + 0.1))
        judged = 0
        for name, spot in city.spots.items():
            if "piece" in spot:
                a, b = spot["points"]
                length = math.dist(a[:2], b[:2])
                for gone in range(0, 90, 2):
                    at = [p + (q - p) * gone / length for p, q in zip(a, b)]
                    self.assertGreaterEqual(city.ground.nearest(at, only=spot["ignore"])[0], 33.0, f"{name} after {gone} cm")
                judged += 1
        self.assertEqual(judged, 54)
        for name, (edge, square, _) in scripts.edges(city).items():
            for turn, angle, aside in scripts.every_crossing():
                x, y, _ = city.spots[f"{name} {turn} {angle} {aside}"]["points"][0]
                way = math.radians(square + turn)
                square_on = (edge[0] - x) * math.cos(way) + (edge[1] - y) * math.sin(way)
                touches = 0 if name == "quay-stair-edge" else scripts.meets_edge(angle)
                self.assertGreaterEqual(square_on / math.cos(math.radians(angle)), touches + 89.9, f"{name} {turn} {angle} {aside}")

    def test_the_walks_beside_walls_are_whole_frames_of_fixed_keys(self):
        data = self.made["PT-47-walls"]
        self.assertFalse([s for s in data["steps"] if s["op"] == "hero_route"])
        for step in data["steps"]:
            if step["op"] == "hero_hold":
                self.assertAlmostEqual(step["durationSec"] * 30, round(step["durationSec"] * 30), delta=0.01)
        self.assertEqual([(c["log"], c["params"]) for c in data["across"]], [
            ("PT-47-wall-end.json", {"pulls": 2}), ("PT-47-post.json", {"passes": 2}), ("PT-47-door.json", {"pulls": 2})])

    def test_every_door_log_is_judged_for_stops(self):
        """F-07: through the door without stopping, in and out."""
        checks = [(c["log"], c["rule"]) for name in ("PT-41-doors", "PT-41-stairs") for c in self.made[name]["checks"]]
        for log in {log for log, _ in checks}:
            self.assertLessEqual({(log, "walkway"), (log, "snagging")}, set(checks))
        routes = playtest.routes_of(self.made["PT-41-doors"], "PT-41-door-D3-21-jog.json")
        self.assertEqual((len(routes), routes[1]), (2, routes[0][::-1]))

    def test_the_survey_knows_every_flight_that_a_script_walks(self):
        """The rules judge by this file, so it has to be the one the survey makes and to cover the tests."""
        found = survey.load()
        self.assertEqual(survey.FLIGHTS.read_text(encoding="utf-8"), survey.text(survey.flights(scripts.load_city())))
        names = {flight["name"] for flight in found}
        self.assertLessEqual({"ST-05b-F6", "south-arch-1", "warehouse", "D3-21-porch", "D5-05-porch", "D4-02-steps"}, names)
        for name in ("PT-41-doors", "PT-41-stairs", "PT-42", "PT-46-hands-off", "PT-38-slopes"):
            steps = self.made[name]["steps"]
            for check in self.made[name]["checks"]:
                if check["params"].get("stairs") or check["params"].get("flight") or check["rule"] == "hands_off" \
                        or "stairs" in check["params"].get("subject", ""):
                    line = [point for route in playtest.routes_of({"steps": steps}, check["log"]) for point in route]
                    self.assertTrue(any(self.crosses(line, flight) for flight in found), check["log"])

    @staticmethod
    def crosses(line, flight):
        """True when a route goes over the middle of a flight."""
        mid = [(a + b) / 2 for a, b in zip(flight["foot"], flight["head"])]
        for a, b in zip(line, line[1:]):
            length = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
            share = max(0, min(1, ((mid[0] - a[0]) * (b[0] - a[0]) + (mid[1] - a[1]) * (b[1] - a[1])) / length)) if length else 0
            near = [p + (q - p) * share for p, q in zip(a, b)]
            if abs(near[0] - mid[0]) + abs(near[1] - mid[1]) < flight["width"] / 2 and abs(near[2] - mid[2]) < 60:
                return True
        return False

    def test_every_camera_log_is_checked_for_walls(self):
        """PT-45 to PT-50: each log has at least one rule that looks at what is round the lens."""
        looking = {"resting_frame", "limit", "mouse_wins", "same_path", "threshold", "corner", "pumping"}
        for name, data in self.made.items():
            if "PT-45" <= name[:5] <= "PT-50":
                checks = (*data["checks"], *data.get("across", ()))
                for log in {check["log"] for check in checks}:
                    self.assertTrue(looking & {c["rule"] for c in checks if c["log"] == log}, log)

    def test_baseline_time_steps(self):
        for name, data in self.made.items():
            wanted = {"PT-49": [60], "PT-51": [30]}.get(name[:5], [30, 60, 120])
            self.assertEqual(data["fps"], wanted, name)


class Spots(unittest.TestCase):
    """The three ways a bad start got through on 8e2f0e7f, each with the smallest measurement that shows it."""
    class Clear:
        @staticmethod
        def nearest(point):
            return 150.0, ""

    def pick(self, change=None, flat=lambda point: True, **more):
        stations = [(m, (float(m), 0.0, 200.0)) for m in range(-165, 106, 15)]
        option = {"stations": stations, "least": (75, 60), "within": 20, "keep": {"ignore": ["SM_Crate"]}, **more}
        found = {m: (200.0, set()) for m, _ in stations}
        found.update(change or {})
        return measure.pick(option, [found[m] for m, _ in stations], self.Clear, flat)

    def test_a_clear_line_is_used_in_full(self):
        self.assertEqual(self.pick(), [[-165.0, 0.0, 200.0], [105.0, 0.0, 200.0]])

    def test_a_shut_door_at_the_start(self):
        door = {m: (200.0, {"SM_Door_Lattice_90"}) for m in (-165, -150, -135)}
        self.assertEqual(self.pick(door)[0][0], -120.0)
        self.assertIsNone(self.pick({m: door[-165] for m in range(-165, -74, 15)}))
        leaves = measure.shut_doors()
        double = [leaf for leaf in leaves if math.dist(leaf["at"][:2], (-11251.6, -18301.4)) < 200]
        self.assertEqual(len(double), 2)  # both leaves of D3-35, the door she was pushed away from

    def test_a_wall_across_the_line(self):
        """Both ends were fine and the wall of D2-03 stood between them."""
        self.assertIsNone(self.pick({-60: (200.0, {"SM_House_D2_03"})}))
        self.assertEqual(self.pick({-120: (200.0, {"SM_House_D2_03"})})[0][0], -105.0)
        self.assertIsNotNone(self.pick({0: (250.0, {"SM_Crate"})}, over=True))  # the piece under test may be in the way

    def test_a_slot_under_the_sill_is_bridged_and_a_hole_is_not(self):
        self.assertEqual(self.pick({0: (None, set())})[0][0], -165.0)
        self.assertIsNone(self.pick({0: (None, set()), -15: (None, set())}))
        self.assertEqual(self.pick({-165: (None, set())})[0][0], -150.0)  # and never a place to stand

    def test_a_joint_between_two_slabs_is_no_hole(self):
        """One ray at the hall sill fell between two boards and ruled out all 18 lines over it."""
        with mock.patch.object(measure, "rays", lambda points: [None if x == 0 and y == 0 else 199.0 for x, y, _ in points]):
            self.assertEqual(measure.floors([(0, 0, 200.0)]), [199.0])
        with mock.patch.object(measure, "rays", lambda points: [None] * len(points)):
            self.assertEqual(measure.floors([(0, 0, 200.0)]), [None])

    def test_a_stone_narrower_than_her_feet(self):
        """The quay: 223 under the middle of her, 200 all round it."""
        self.assertEqual(self.pick(flat=lambda point: point[0] > -140)[0][0], -135.0)
        with mock.patch.object(measure, "rays", lambda around: [200.0] * len(around)):
            self.assertEqual(measure.level([(0, 0, 200.0), (0, 0, 223.0), (0, 0, 206.0)], []), [True, False, True])
            step = [{"foot": [0, 0, 200], "head": [300, 0, 380], "width": 300}]
            self.assertEqual(measure.level([(0, 0, 223.0)], step), [True])  # beside a flight the floor is not level


class Survey(unittest.TestCase):
    def test_a_porch_on_a_steep_apron_has_shorter_treads(self):
        """D5-05: four risers of 15 cm and three treads of 26. The room in the house table is for two of 31, and the survey
        once divided it by that. D3-21 stands on level ground and has the usual tread."""
        city = scripts.City()
        by_name = {flight["name"]: flight for flight in survey.load()}
        for lot, tread, count in (("D5-05", 26.0, 3), ("D3-21", 31.0, 1)):
            table, _ = city.rooms[f"{lot}_R1"]
            foot, head, _, going = survey.porch(city.lots[lot], table["steps"]["rect"])
            run = 100 * math.dist(foot[:2], head[:2])
            self.assertAlmostEqual(100 * going, tread)
            self.assertAlmostEqual(run, count * tread, delta=0.1)
            saved = by_name[f"{lot}-porch"]
            self.assertEqual(saved["tread"], tread)
            self.assertAlmostEqual(math.dist(saved["foot"][:2], saved["head"][:2]), run, delta=0.1)
        self.assertLess(math.dist(by_name["D5-05-porch"]["foot"][:2], (11116.8, -15159.3)), 0.2)
        self.assertEqual({name for name, flight in by_name.items() if flight["tread"] == 26.0 and flight["kind"] == "porch"},
                         {f"{lot}-porch" for lot in ("D3-23", "D3-32", "D3-47", "D3-49", "D5-03", "D5-05", "D5-07")})

    def test_the_tread_is_read_from_the_drawn_steps(self):
        def ground(depth, risers=4):
            return [min(risers, max(0, (at - 10) // depth + 1)) * 15.0 for at in range(10 + depth * risers + 20)]
        for depth in (26, 31):
            steps = measure.risers(ground(depth))
            self.assertEqual([rise for _, rise in steps], [15.0] * 4)
            self.assertEqual(measure.tread_depth({"tread": 31.0}, steps), depth)  # 26 is seen although the survey says 31
        self.assertEqual(measure.risers([0.0] * 20 + [-6.0] * 2 + [0.0] * 20), [])  # a joint
        self.assertEqual(measure.tread_depth({"tread": 31.0}, [(0, 12), (30, 42), (62, 15)]), 31)  # a crate on the second step
        self.assertIsNone(measure.tread_depth({"tread": 31.0}, [(0, 15)]))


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
                (target / str(fps) / "a.json").write_text(json.dumps(make(2, 60, speed_x=380).data), encoding="utf-8")
            rows = playtest.judge([self.script], [30, 60], target)
            self.assertEqual([r["status"] for r in rows], [rules.BLOCKED, *[rules.PASS] * 3])  # the first ran at the wrong step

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

    def test_a_fault_belongs_to_the_script_that_made_it(self):
        """`-back` stands before its sibling in a batch and once took the blame for it."""
        mark = "[1][2]LogMurimGame: Warning: Playtest assertion failed: hero_place "
        text = (f"{mark}(PT-39-obstacles: set-up fault: not standing after 1 s. Placed at 1, 2, 3)\n" * 2
                + f"{mark}(PT-39-obstacles-back: set-up fault: at another height)\n{mark}(from an older build)\n")
        found = playtest.sort_faults(text, ["PT-39-obstacles-back", "PT-39-obstacles"])
        self.assertEqual(found["PT-39-obstacles"], ["hero_place (set-up fault: not standing after 1 s. Placed at 1, 2, 3)"])
        self.assertEqual(found["PT-39-obstacles-back"], ["hero_place (set-up fault: at another height)",
                                                         "hero_place (from an older build), script not named"])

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


def in_and_out(t):
    return 400 * min(t, 5 - t) - 500


PUSH = ((0.5, "key_move"), (4.5, "key_release"))
UP_AND_DOWN = [flight(100, 300, 30, 200, "up"), flight(600, 800, 30, -200, "down")]  # stands in for flights.json
STAIRS = dict(stairs=1, x=lambda t: 200 * t, z=lambda t: 200 * max(0, min(1, t - 0.5, 4 - t)), events=ROUTE)
# rule -> (its parameters, a log that breaks it). One line for every rule that can fail.
BROKEN = {
    "speed_rhythm": ({"gait": "jog"}, dict(events=PUSH, gait=2, speed_x=300)),
    "drawn_facing": ({"subject": "x", "gait": "jog"}, dict(events=PUSH, gait=2, speed_x=380, pelvisYaw=90, leftFootYaw=100,
                                                           rightFootYaw=100, leftDown=1, rightDown=1)),
    "start_time": ({"gait": "jog"}, dict(events=PUSH, speed_x=lambda t: 200 * (t > 0.5))),
    "stop_time": ({"gait": "jog"}, dict(events=PUSH, speed_x=380)),
    "reverse_time": ({"gait": "jog"}, dict(events=((0.1, "key_move"), (2.0, "key_move")), speed_x=380)),
    "foot_contact": ({"subject": "x", "gaits": ["jog"]}, dict(gait=2, vx=380, **feet(3, slide=20))),
    "snagging": ({"subject": "x"}, dict(events=ROUTE, speed_x=lambda t: 0 if 2 < t < 3 else 380)),
    "furniture": ({"subject": "x", "at": [0, 0]}, dict(events=PUSH, names=["Furniture:A:A"], blocker=lambda t: 0 if t > 1 else -1,
                                         floor=lambda t: 0 if t > 2 else -1, z=lambda t: 45 if t > 2 else 0)),
    "walkway": ({"subject": "x"}, dict(events=ROUTE, speed_x=380, grounded=lambda t: not 2 < t < 3)),
    "walk_toggle": ({"subject": "x"}, dict(events=((0.1, "key_walk"),), forward=1, speed_x=380)),
    "jump": ({}, dict(events=((1.0, "key_jump"),), z=lambda t: max(0.0, 90 - 800 * (t - 1.35) ** 2), grounded=lambda t: not 1.02 < t < 1.68,
                      jumpStarted=lambda t: 1.02 < t < 1.035)),
    "jump_window": ({"kind": "late"}, dict(events=((1.05, "key_jump"),), grounded=lambda t: t < 1)),
    "input_delay": ({"subject": "x"}, dict(events=PUSH)),
    "water_return": (dict(water=-100, end=[0, 0, 0], quay=[3000, 0, 0], width=400),
                     dict(grounded=lambda t: t < 1, z=lambda t: -200 if t > 1 else 0)),
    "fall_lands": ({"ground": 0}, dict(grounded=lambda t: t < 1)),
    "resting_frame": ({}, dict(distance=500)),
    "steady_lens": ({}, dict(setSpeed=lambda t: (140, 380, 590)[int(t) % 3], vx=lambda t: (140, 380, 590)[int(t) % 3],
                             fov=lambda t: 75 + (t > 2))),
    "limit": ({}, dict(vx=380, cx=-700, cy=0, cz=160)),
    "hands_off": ({}, dict(camYaw=lambda t: 5 * t, **STAIRS)),
    "mouse_wins": ({}, dict(lookX=lambda t: t > 2, autoTurn=1)),
    "threshold": ({"box": [0, -300, -10, 1000, 300, 300, 0, 0, 0]}, dict(
        events=ROUTE, x=in_and_out, cx=lambda t: in_and_out(t) + (-350 if t < 2.5 else 350), cy=0, cz=160,
        names=["Structure:A:A"], lensIn=0)),
    "corner": ({"subject": "x", "at": [0, 0]}, dict(vx=lambda t: 140 * (t < 0.3), events=((0.5, "turn_begin"), (4.6, "turn_end")), headX=-1.0,
                                                    camYaw=lambda t: 90 * t)),
    "pumping": ({"subject": "x"}, dict(vx=380, events=[(0.4 * i + when, name) for i in range(10)
                                                         for when, name in ((0.2, "key_move"), (0.4, "key_release"))], cy=0, cz=0,
                                       cx=lambda t: -350 - 30 * (int(t * 10) % 2))),
}


class WholeRun(unittest.TestCase):
    """The command itself, from its arguments to the zip, with a stand-in for the game."""

    def run_main(self, folder, scripts_, logs, *args, crash_on=()):
        root = Path(folder)

        def game(arguments, name):
            batch, run_id = arguments[0].partition("=")[2], arguments[2].partition("=")[2]
            fps = int(next(a for a in arguments if a.startswith("-fps=")).partition("=")[2])
            captures = root / "Saved/PlaytestCaptures"
            captures.mkdir(parents=True, exist_ok=True)
            for path in json.loads((root / batch).read_text(encoding="utf-8"))["scripts"]:
                script = json.loads((root / path).read_text(encoding="utf-8"))
                if script["id"] in crash_on:
                    break
                for log in script["evidence"]:
                    data = {**make(5, fps, **logs(log, fps)).data, "runId": run_id}
                    (captures / log).write_text(json.dumps(data), encoding="utf-8")
            (root / name).write_text(f"Load map complete {playtest.MAP}\n", encoding="utf-8")
            return root / name
        import compiled
        out = io.StringIO()
        with mock.patch.multiple(playtest, ROOT=root, RESULTS=root / "Saved/HeroPlaytest", start_editor=game,
                                 select=lambda ids: scripts_, build_identity=lambda packaged: {"b": 1}), \
                mock.patch.object(compiled, "stale", return_value=""), contextlib.redirect_stdout(out):
            code = playtest.main([*args, "--zip"])
        target = root / "Saved/HeroPlaytest/editor"
        results = json.loads(next(target.glob("results-*.json")).read_text(encoding="utf-8"))["results"]
        with zipfile.ZipFile(target.with_suffix(".zip")) as bundle:
            return code, results, next(target.glob("report-*.md")).read_text(encoding="utf-8"), bundle.namelist()

    def script(self, name, checks, **more):
        return {"id": name, "fps": [60], "resolution": [1280, 720], "headless": False, "checks": checks,
                "evidence": sorted({c["log"] for c in (*checks, *more.get("across", ()))}), **more}

    def test_every_rule_can_fail_and_the_report_is_still_written(self):
        self.assertEqual(set(BROKEN), set(rules.RULES) - {"framing"})  # pictures are never failed by a script
        checks = [{"rule": rule, "log": f"{rule}.json", "params": params} for rule, (params, _) in BROKEN.items()]
        whole = [self.script("PT-36", checks), self.script("PT-47", [], fps=[30, 60, 120], across=[
            {"rule": "same_path", "log": "path.json"}])]

        def logs(name, fps):
            return dict(x=lambda t: 200 * t, cx=lambda t: fps * t, cy=0, cz=0) if name == "path.json" else BROKEN[name[:-5]][1]
        with tempfile.TemporaryDirectory() as folder:
            steps = Path(folder) / "flights.json"
            steps.write_text(json.dumps(UP_AND_DOWN), encoding="utf-8")
            with mock.patch.object(rules, "FLIGHTS_JSON", steps):
                code, results, report, packed = self.run_main(folder, whole, logs)
        self.assertEqual(code, 1)
        self.assertFalse([r for r in results if "itself broke" in r.get("note", "")])
        for rule in BROKEN:
            self.assertIn(rules.FAIL, [r["status"] for r in results if r.get("log") == f"{rule}.json"], rule)
        self.assertIn(rules.FAIL, [r["status"] for r in results if r["id"] == "PT-47"])
        self.assertEqual(report.count("\n| PT-") - report.count("\n| PT-36 | Speed") - report.count("\n| PT-47 | Mouse"),
                         sum(r["status"] in (rules.FAIL, rules.BLOCKED) for r in results)
                         + sum(r["status"] == rules.RECORDED or bool(r.get("shown")) for r in results))
        self.assertTrue({"editor/results-all.json", "editor/report-all.md", "editor/60/jump.json"} <= set(packed))

    def test_two_logs_of_a_time_step_are_judged_as_one_route(self):
        """PT-46: up on the way out, down on the way back. Judged for each time step, and blocked when one is missing."""
        whole = [self.script("PT-46", [], fps=[30, 60], evidence=["out.json", "back.json"], together=[
            {"rule": "hands_off_pair", "logs": ["out.json", "back.json"]}])]

        def logs(turning, name, _):
            up = name == "out.json"
            return dict(events=ROUTE, stairs=1, x=lambda t: 200 * t, camYaw=lambda t: turning * t,
                        z=lambda t: 200 * (min(1, max(0, t - 0.5)) if up else 1 - min(1, max(0, t - 0.5))),
                        survey=())
        for turning, wanted in ((0, set()), (2, {rules.FAIL})):
            with tempfile.TemporaryDirectory() as folder:
                steps = Path(folder) / "flights.json"
                steps.write_text(json.dumps([flight(100, 300, 30, 200)]), encoding="utf-8")
                with mock.patch.object(rules, "FLIGHTS_JSON", steps):
                    _, results, _, _ = self.run_main(folder, whole, lambda name, fps: logs(turning, name, fps))
            found = [r for r in results if r["id"] == "PT-46"]
            self.assertEqual({r["fps"] for r in found}, {30, 60})
            self.assertEqual(len(found), 10, found)
            self.assertEqual({r["status"] for r in found} - {rules.PASS}, wanted, found)

    def test_rules_over_several_logs_refuse_what_the_others_refuse(self):
        """Logs of an older script, or of another time step than their folder says, are blocked there too."""
        def script(end):
            return self.script("PT-47", [], fps=[30, 60, 120], evidence=["path.json"], steps=[{"op": "hero_hold", "end": end}],
                               across=[{"rule": "same_path", "log": "path.json"}])

        def logs(_, fps):
            return dict(x=lambda t: 200 * t, cx=lambda t: 200 * t - 350, cy=75, cz=160)
        with tempfile.TemporaryDirectory() as folder:
            self.run_main(folder, [script(1)], logs)
            _, same, _, _ = self.run_main(folder, [script(1)], None, "--judge-only")
            _, changed, _, _ = self.run_main(folder, [script(2)], None, "--judge-only")
            kept = Path(folder) / "Saved/HeroPlaytest/editor"
            (kept / "60/path.json").write_bytes((kept / "30/path.json").read_bytes())
            _, mixed, _, _ = self.run_main(folder, [script(1)], None, "--judge-only")
        self.assertNotIn(rules.BLOCKED, [r["status"] for r in same])
        self.assertIn("changed since this log was played", changed[0]["note"])
        self.assertIn("the log ran at 30 fps", mixed[0]["note"])

    def test_the_zip_is_made_after_a_crash(self):
        whole = [self.script(name, [{"rule": "limit", "log": f"{name}.json", "params": {}}])
                 for name in ("PT-40", "PT-41", "PT-42")]
        with tempfile.TemporaryDirectory() as folder:
            code, results, report, packed = self.run_main(folder, whole, lambda *_: {"speed_x": 380}, crash_on=("PT-41",))
        self.assertEqual(code, 1)
        self.assertEqual([r["status"] for r in results], [*[rules.PASS] * 3, rules.BLOCKED, *[rules.PASS] * 3])
        self.assertTrue({"editor/60/PT-40.json", "editor/60/PT-42.json", "editor/report-all.md"} <= set(packed))
        self.assertIn("no log PT-41.json", report)

    def test_a_pivot_is_judged_by_the_route_and_named_in_the_report(self):
        steps = [{"op": "hero_log_begin", "output": "a.json"},
                 {"op": "hero_route", "waypointsCm": [[0, 0, 0], [760, 0, 0], [50, 554, 0]]}, {"op": "hero_log_end"},
                 {"op": "hero_log_begin", "output": "b.json"}, {"op": "hero_route", "waypointsCm": [[0, 0, 0], [9, 0, 0]]}]
        checks = [{"rule": "snagging", "log": f"{name}.json", "params": {"subject": name}} for name in "ab"]
        slow = dict(events=((0.0, "route_begin"), (3.9, "route_done")), forward=1, x=760,
                    camYaw=lambda t: min(142, max(0, (t - 2) * 360)), vx=lambda t: 100 if 2.34 < t < 2.7 else 380)
        with tempfile.TemporaryDirectory() as folder:
            _, results, report, _ = self.run_main(folder, [self.script("PT-39", checks, steps=steps)], lambda *_: slow)
            again, judged, _, _ = self.run_main(folder, [self.script("PT-39", checks, steps=steps)], None, "--judge-only")
            other = [*steps[:1], {"op": "hero_route", "waypointsCm": [[5, 0, 0], [9, 0, 0]]}, *steps[2:]]
            _, moved, _, _ = self.run_main(folder, [self.script("PT-39", checks, steps=other)], None, "--judge-only")
        self.assertEqual([r["status"] for r in results], [rules.PASS, rules.PASS, rules.PASS, rules.RECORDED,
                                                        rules.PASS, rules.FAIL, rules.PASS])
        self.assertIn("## Allowed pivots", report)
        self.assertRegex(report, r"pivot at \(760, 0\), 0\.\d\d s of 0\.50 s allowed")
        self.assertEqual((again, judged), (1, results))  # the saved logs give the same answer without the game
        self.assertEqual({r["status"] for r in moved}, {rules.BLOCKED})
        self.assertIn("changed since this log was played", moved[0]["note"])

    def test_a_fault_in_the_tool_costs_neither_report_nor_zip(self):
        whole = [self.script("PT-40", [{"rule": rule, "log": "a.json", "params": {}} for rule in ("jump", "limit")])]
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(rules.RULES, {"jump": lambda log: [][1]}):
                _, results, report, _ = self.run_main(folder, whole, lambda *_: {"speed_x": 380})
            self.assertEqual([r["status"] for r in results], [rules.BLOCKED, rules.PASS, rules.PASS, rules.PASS])
            self.assertIn("the rule itself broke: IndexError", report)
            archive = Path(folder) / "Saved/HeroPlaytest/editor.zip"
            archive.unlink()
            with mock.patch.object(playtest, "judge", side_effect=RuntimeError), self.assertRaises(RuntimeError):
                self.run_main(folder, whole, lambda *_: {"speed_x": 380})
            self.assertTrue(archive.is_file())

    def test_any_numpy_value_can_be_written(self):
        rows = [{"id": "PT-36", "check": "x", "fps": np.int32(30), "status": rules.FAIL, "what": "x", "frame": np.int64(4),
                 "time": np.float32(0.5), "value": np.float64(1), "ok": np.bool_(True), "numbers": {"a": np.arange(2)}}]
        with tempfile.TemporaryDirectory() as folder:
            playtest.write_results(Path(folder), "x", rows, [], {"path": Path("a")})
            row = json.loads((Path(folder) / "results-x.json").read_text(encoding="utf-8"))["results"][0]
        self.assertEqual((row["frame"], row["ok"], row["numbers"]["a"]), (4, True, [0, 1]))


if __name__ == "__main__":
    unittest.main()
