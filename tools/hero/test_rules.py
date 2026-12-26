"""Every rule must pass a log made to the baseline, fail one that misses it and be BLOCKED without evidence."""
import json
import math
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tools.hero import rules, telemetry
from tools.hero.rules import BLOCKED, FAIL, PASS, RECORDED, REVIEW

SOURCE = Path(__file__).resolve().parents[2] / "Source/MurimGame/Private/Automation/MurimHeroPlaytest.cpp"
COLUMNS = re.findall(r'TEXT\("(\w+)"\)', SOURCE.read_text(encoding="utf-8").split("Columns[] = {")[1].split("};")[0])
NOTHING = ("blocker", "floor", "lensIn", "headHiddenBy")


def make(seconds, fps=60, events=(), names=(), **columns):
    """A hero standing in the open, with the given columns replaced. A value may be a function of time."""
    t = np.arange(1, round(seconds * fps) + 1) / fps
    base = {name: np.zeros(len(t)) for name in COLUMNS}
    base.update({name: np.full(len(t), -1.0) for name in NOTHING})
    base.update(t=t, dt=t * 0 + 1 / fps, grounded=t * 0 + 1, fov=t * 0 + 75, opacity=t * 0 + 1, setSpeed=t * 0 + 380,
                onScreen=t * 0 + 1, stride=t * 1.5 % 1)
    for name, value in columns.items():
        base[name] = np.array([value(x) for x in t], float) if callable(value) else np.broadcast_to(value, len(t)) * 1.0
    if "speed_x" in base:
        base["vx"] = base.pop("speed_x")
        base["x"] = np.cumsum(base["vx"]) / fps
    if "cx" not in columns:
        base["cx"], base["cy"], base["cz"] = base["x"] - 350, base["y"] + 75, base["z"] + 160
        if "distance" not in columns:
            base["distance"] = t * 0 + 350
    data = {"schemaVersion": 1, "completed": True, "frameSec": 1 / fps, "viewport": [2560, 1440], "columns": COLUMNS,
            "mouseDegPerCount": 0.14, "sensitivity": 1.0, "setupFault": "", "testDistanceCm": 0, "names": list(names),
            "events": [{"t": when, "name": name, "value": 0} for when, name in events],
            "rows": np.stack([base[name] for name in COLUMNS], 1).tolist()}
    return telemetry.Log(data)


def status(results):
    return [r.status for r in results]


def ramp(start, spent, full):
    return lambda t: full * min(1, max(0, (t - start) / spent))


def feet(steps, slide=0.0, speed=380.0):
    """Left and right feet planted for 40% of a stride each, half a stride apart."""
    def side(offset):
        def down(t):
            return float((t * steps / 2 + offset) % 1 < 0.4)

        def x(t):
            into = ((t * steps / 2 + offset) % 1) / (steps / 2)
            return (t - into) * speed + slide * into
        return down, x
    (ld, lx), (rd, rx) = side(0.0), side(0.5)
    return dict(leftDown=ld, leftScore=ld, lx=lx, rightDown=rd, rightScore=rd, rx=rx)


ROUTE = ((0.5, "route_begin"), (0.5, "key_move"), (4.0, "route_done"))


NEEDS = dict(foot_contact={"subject": "x", "gaits": ["jog"]}, drawn_facing={"subject": "x", "gait": "jog"}, speed_rhythm={"gait": "jog"}, start_time={"gait": "jog"}, stop_time={"gait": "jog"},
             reverse_time={"gait": "jog"}, snagging={"subject": "x"}, furniture={"subject": "x", "at": [0, 0]},
             walkway={"subject": "x"}, walk_toggle={"subject": "x"}, jump_window={"kind": "early"}, water_return=dict(water=0, end=[0, 0, 0], quay=[1, 0, 0], width=400),
             input_delay={"subject": "x"}, threshold={"box": [0] * 9}, corner={"subject": "x"},
             pumping={"subject": "x"}, framing={"metres": 2}, fall_lands={"ground": 0})


class Reading(unittest.TestCase):
    def test_a_missing_or_cut_log_blocks(self):
        with self.assertRaises(rules.BadLog):
            telemetry.load(Path("nowhere/PT-36.json"))
        log = make(1)
        with self.assertRaises(rules.BadLog):
            telemetry.Log({**log.data, "completed": False})
        with self.assertRaises(rules.BadLog):
            telemetry.Log({**log.data, "rows": []})
        with self.assertRaisesRegex(rules.BadLog, "set-up fault"):
            telemetry.Log({**log.data, "setupFault": "set-up fault: not standing after 1 s. Placed at 1, 2, 3"})
        self.assertEqual(status(rules.apply("jump", make(1), {})), [BLOCKED])
        far = telemetry.Log({**log.data, "testDistanceCm": 600})
        self.assertEqual(status(rules.apply("limit", far, {})), [BLOCKED])

    def test_no_rule_passes_an_idle_log(self):
        """Nothing happened, so nothing may be proved. Only the resting frame is about a hero who stands."""
        for name in rules.RULES:
            if name != "resting_frame":
                self.assertNotIn(PASS, status(rules.apply(name, make(3), NEEDS.get(name, {}))), name)


class Movement(unittest.TestCase):
    def test_speed_and_rhythm(self):
        def run(speed, steps):
            return rules.speed_rhythm(make(5, events=[(0.5, "key_move"), (4.9, "key_release")], gait=2,
                                           speed_x=speed, **feet(steps)), "jog")
        self.assertEqual(status(run(380, 3.0)), [PASS, PASS])
        self.assertEqual(status(run(390, 3.0)), [PASS, PASS])
        self.assertEqual(status(run(393, 3.0)), [FAIL, PASS])
        self.assertEqual(status(run(380, 3.3)), [PASS, FAIL])
        dip = rules.speed_rhythm(make(5, events=[(0.5, "key_move")], gait=2, **feet(3),
                                      speed_x=lambda t: 300 if 3 < t < 3.02 else 380), "jog")
        self.assertEqual(dip[0].status, FAIL)
        self.assertAlmostEqual(dip[0].time, 3.017, places=2)

    def test_drawn_direction(self):
        def run(turned, toe=12.0, swing=10.0, facing=170.0, moves=0.0, gait="jog", air=0.0, right_down=0.4):
            way = math.radians(facing + moves)

            def down(offset, share):
                return lambda t: not gait or (t * 1.5 + offset) % 1 < share
            left, right = down(0, 0.4), down(0.5, right_down)
            return status(rules.drawn_facing(make(
                5, events=[(0.5, "key_move"), (4.9, "key_release")], gait=2 if gait else 0, facing=facing,
                vx=380 * math.cos(way), vy=380 * math.sin(way),
                pelvisYaw=lambda t: facing + turned + swing * math.sin(2 * math.pi * 1.5 * t),
                leftDown=left, rightDown=right,
                leftFootYaw=lambda t: facing + turned - toe + (0 if left(t) else air),
                rightFootYaw=lambda t: facing + turned + toe - 360 + (0 if right(t) else air)), "x", gait))
        self.assertEqual(run(0), [PASS] * 3)
        self.assertEqual(run(3), [PASS] * 3)
        self.assertEqual(run(90), [FAIL, FAIL, PASS])  # the clips of the first build
        self.assertEqual(run(-90, gait=None), [FAIL, FAIL])
        self.assertEqual(run(180), [FAIL, FAIL, PASS])
        self.assertEqual(run(0, toe=60), [PASS, FAIL, PASS])
        self.assertEqual(run(0, moves=30), [PASS, PASS, FAIL])
        self.assertEqual(run(0, air=150), [PASS] * 3)               # a foot in the air may point anywhere
        self.assertEqual(run(12, air=-150), [FAIL, FAIL, PASS])     # and cannot hide one that is turned on the ground
        self.assertEqual(run(0, toe=30, right_down=0.1), [PASS] * 3)  # each foot weighs the same, however long it is down
        self.assertEqual(run(0, right_down=0), [BLOCKED])
        nobody = make(3, pelvisYaw=float("nan"), leftFootYaw=float("nan"), rightFootYaw=float("nan"))
        self.assertEqual(status(rules.drawn_facing(nobody, "standing")), [BLOCKED])

    def test_a_rescue_is_not_a_finished_walk(self):
        log = make(5, events=ROUTE, speed_x=380, rescues=lambda t: t > 2)
        self.assertEqual(status(rules.walkway(log, "x"))[0], FAIL)

    def test_start_and_stop(self):
        for fps in (30, 60, 120):
            def start(spent):
                return status(rules.start_time(make(3, fps, [(0.5, "key_move")], gait=3,
                                                    speed_x=ramp(0.5, spent, 590)), "sprint"))
            self.assertEqual(start(0.38), [PASS], fps)
            self.assertEqual(start(0.50), [FAIL], fps)
            self.assertEqual(start(0.25), [FAIL], fps)

            def stop(spent):
                return status(rules.stop_time(make(3, fps, [(1.0, "key_release")],
                                                   speed_x=lambda t: 380 * min(1, max(0, 1 - (t - 1) / spent))), "jog"))
            self.assertEqual(stop(0.20), [PASS], fps)
            self.assertEqual(stop(0.35), [FAIL], fps)

    def test_a_hero_who_never_gets_up_to_speed_fails(self):
        log = make(3, events=[(0.5, "key_move")], speed_x=ramp(0.5, 0.2, 200))
        self.assertEqual(status(rules.start_time(log, "jog")), [FAIL])
        self.assertEqual(status(rules.apply("stop_time", make(3, events=[(1, "key_release")], speed_x=200),
                                            {"gait": "jog"})), [BLOCKED])

    def test_reverse(self):
        def run(spent):
            return status(rules.reverse_time(make(
                4, events=[(0.1, "key_move"), (2.0, "key_move")],
                speed_x=lambda t: 590 - 1180 * min(1, max(0, (t - 2) / spent))), "sprint"))
        self.assertEqual(run(0.65), [PASS])
        self.assertEqual(run(0.80), [FAIL])

    def contact(self, params=None, **more):
        """A jog. The feet are drawn where `more` puts them."""
        log = make(3, **{"gait": 2, "speed_x": 380, **feet(3), **more})
        return rules.apply("foot_contact", log, {"subject": "x", "gaits": ["jog"], **(params or {})})

    def test_foot_contact(self):
        self.assertEqual(status(self.contact()), [PASS, RECORDED])
        self.assertEqual(status(self.contact(**feet(3, slide=10))), [PASS, RECORDED])
        self.assertEqual(status(self.contact(**feet(3, slide=20))), [FAIL, RECORDED])
        lifted = dict(leftScore=1, leftDown=1, lx=0, lz=lambda t: 4 if t > 2 else 0)
        self.assertEqual(self.contact(**lifted)[0].status, FAIL)
        self.assertEqual(status(self.contact(leftScore=0, rightScore=0)), [BLOCKED])
        self.assertEqual(status(self.contact(leftScore=float("nan"))), [BLOCKED])

    def test_a_slip_after_the_hold_is_lost_is_measured(self):
        """The leg runs out of reach half way through the plant, the solver lets go and the foot slides on."""
        def into(t):
            return (t * 1.5) % 1 / 1.5

        slip = dict(leftDown=lambda t: into(t) < 0.12, leftOutOfReach=lambda t: 0.12 <= into(t) < 0.4 / 1.5,
                    lx=lambda t: (t - into(t)) * 380 + max(0.0, into(t) - 0.12) * 100, leftFloor=-1.0)
        found = self.contact(**slip)
        self.assertEqual(status(found), [FAIL, RECORDED])
        self.assertLess(found[1].value, 0.95)
        self.assertIn("let go longest at", found[1].note)
        self.assertGreater(found[1].numbers["outOfReach"], 0.2)
        self.assertAlmostEqual(found[1].numbers["aboveFloorMost"], 1.0)

    def test_a_log_has_to_show_what_it_is_named_for(self):
        self.assertEqual(status(self.contact(speed_x=100)), [BLOCKED])  # she never got going
        self.assertEqual(status(self.contact({"turned": 90})), [BLOCKED])
        self.assertEqual(self.contact({"turned": 90}, facing=lambda t: 150 + 90 * (t > 1))[0].status, PASS)
        self.assertEqual(status(self.contact({"changes": True})), [BLOCKED])
        order = [1, 2, 3, 2, 1, 3, 1, 2]
        speeds = {1: 140, 2: 380, 3: 590}

        def gait(t):
            return order[min(7, int(t / 3 * 8 - 1e-9))]
        every = dict(gait=gait, setSpeed=lambda t: speeds[gait(t)], speed_x=lambda t: speeds[gait(t)])
        found = self.contact({"changes": True, "gaits": ["walk", "jog", "sprint"]}, **every)
        self.assertEqual(status(found), [PASS, RECORDED, RECORDED, RECORDED])

    def test_no_rule_passes_a_walk_that_was_cut_short(self):
        """PT-38 in 2014db6e: the stair walk stopped after 3 m and its perfect feet still passed."""
        params = {rule: value for rule, value in NEEDS.items()}
        for ending in ((3.0, "route_stuck"), (3.0, "route_timeout"), None):
            events = [*ROUTE[:2], *([ending] if ending else [])]
            for rule in rules.RULES:
                log = make(5, events=events, gait=2, speed_x=380, forward=1, walkOn=1, **feet(3))
                found = rules.apply(rule, log, params.get(rule, {}))
                self.assertTrue({FAIL, BLOCKED} & set(status(found)), f"{rule} {ending}")
        waited = make(3, events=[(1.0, "await_timeout")], speed_x=380)
        self.assertEqual(status(rules.apply("limit", waited, {})), [BLOCKED])

    def test_snagging(self):
        def run(dip, spent, events=ROUTE):
            return status(rules.snagging(make(5, events=events, names=["Furniture:SM_Crate:A"], blocker=0,
                                              speed_x=lambda t: 380 * dip if 2 < t <= 2 + spent else 380), "x"))
        self.assertEqual(run(1.0, 0.5), [PASS, PASS])
        self.assertEqual(run(0.85, 0.5), [PASS, PASS])
        self.assertEqual(run(0.5, 0.1), [PASS, PASS])
        self.assertEqual(run(0.5, 0.15), [PASS, FAIL])
        stuck = (*ROUTE[:2], (3.0, "route_stuck"))
        self.assertEqual(run(1.0, 0.0, stuck), [FAIL, PASS])

    def test_the_first_snag_is_named(self):
        found = rules.snagging(make(5, events=ROUTE, names=["Structure:SM_Quay:A"], blocker=lambda t: 0 if t > 2 else -1,
                                    speed_x=lambda t: 0 if 2 < t < 2.5 else 380), "x")[1]
        self.assertIn("SM_Quay", found.note)
        self.assertAlmostEqual(found.time, 2.017, places=2)

    def test_stairs_change_the_set_speed(self):
        def climb(speed):
            return make(5, events=ROUTE, stairs=1, tread=29.5, speed_x=speed)
        self.assertEqual(status(rules.snagging(climb(177), "x")), [PASS, PASS])
        self.assertEqual(status(rules.walkway(climb(177), "x", True)), [PASS] * 3)
        self.assertEqual(status(rules.walkway(climb(200), "x", True)), [PASS, PASS, FAIL])
        self.assertEqual(status(rules.walkway(make(5, events=ROUTE, speed_x=380), "x", True)), [PASS, PASS, FAIL])

    def off_a_stair(self, speed, fps=60, stairs=lambda t: t < 2, tread=20.7):
        """A sprint off a flight at 2 s: the set speed jumps from 233 to 590."""
        return status(rules.snagging(make(4, fps, events=ROUTE[:2] + ((3.9, "route_done"),), setSpeed=590, tread=tread,
                                          stairs=stairs, speed_x=speed), "x"))[1]

    def test_she_may_ease_up_to_speed_off_a_stair(self):
        def ease(t, spent=0.30):
            share = min(1, max(0, (t - 2) / spent))
            return 233 + (590 - 233) * share * share * (3 - 2 * share)
        for fps in (30, 60, 120):
            self.assertEqual(self.off_a_stair(ease, fps), PASS, fps)
            self.assertEqual(self.off_a_stair(lambda t: ease(t, 0.9), fps), FAIL, fps)  # and no longer than that

    def test_the_numbers_from_the_city(self):
        """PT-39 in 53f0ec0d: 230 to 380 at a jog, and she went 232, 241, 258, 281, 305."""
        seen = [232, 241, 258, 281, 305, 328, 349, 366, 377, 380]

        def speed(t):
            return 232 if t < 2 else seen[min(9, int((t - 2) * 30 + 0.01))]
        log = make(4, 30, events=ROUTE[:2] + ((3.9, "route_done"),), stairs=lambda t: t < 2, tread=38.4, speed_x=speed)
        self.assertEqual(status(rules.snagging(log, "x")), [PASS, PASS])

    def test_a_snag_right_after_a_stair_is_still_caught(self):
        def snag(begin, spent, to):
            def speed(t):
                share = min(1, max(0, (t - 2) / 0.30))
                return to if begin < t <= begin + spent else 233 + 357 * share * share * (3 - 2 * share)
            return speed
        for fps in (30, 60, 120):
            self.assertEqual(self.off_a_stair(snag(2.0, 0.2, 0), fps), FAIL, fps)     # stopped dead on the last step
            self.assertEqual(self.off_a_stair(snag(2.0, 0.2, 150), fps), FAIL, fps)   # slower than on the stair itself
            self.assertEqual(self.off_a_stair(snag(2.1, 0.2, 200), fps), FAIL, fps)   # held in the middle of the ease
            self.assertEqual(self.off_a_stair(snag(2.4, 0.2, 400), fps), FAIL, fps)   # just after it
        held = rules.snagging(make(4, events=ROUTE[:2] + ((3.9, "route_done"),), setSpeed=590, tread=20.7,
                                   stairs=lambda t: t < 2, speed_x=snag(2.0, 0.2, 0)), "x")[1]
        self.assertAlmostEqual(held.time, 2.017, places=2)  # from its first frame

    def test_flickering_stairs_cannot_hide_a_snag(self):
        slow = self.off_a_stair(lambda t: 590 if t < 1 else 120, stairs=lambda t: t > 1 and int(t * 10) % 2)
        self.assertEqual(slow, FAIL)

    def corner(self, degrees, slow, fps=60, gait="jog", commanded=None):
        """She runs along x to a corner at (760, 0) at 2 s. There the view swings round at 360 degrees a second."""
        speed = rules.SPEED[gait]
        commanded = degrees if commanded is None else commanded
        at = [2 * speed, 0, 0]
        out = math.radians(degrees)
        asked = 2.0 + 120 / 360  # when the command has changed by 120 degrees

        def ran(t):
            return speed * min(t, 2.0) + min(60.0, 60 * max(0, t - 2))
        log = make(4, fps, events=((0.0, "route_begin"), (3.9, "route_done")), forward=1, setSpeed=speed, x=ran,
                   camYaw=lambda t: min(commanded, max(0, (t - 2.0) * 360)),
                   vx=lambda t: 0.3 * speed if asked < t <= asked + slow + 1e-6 else speed)
        return rules.snagging(log, "x", [[0, 0, 0], at, [at[0] + 900 * math.cos(out), 900 * math.sin(out), 0]])

    def test_a_clean_pivot_where_the_route_turns_back(self):
        for fps in (30, 60, 120):
            for gait, limit in (("jog", 0.50), ("sprint", 0.68)):
                found = self.corner(142, limit - 0.05, fps, gait)
                self.assertEqual(status(found), [PASS, PASS, RECORDED], (fps, gait))
                self.assertRegex(found[2].note, rf"^pivot at \(\d+, 0\), 0\.\d\d s of {limit:.2f} s allowed$")
        self.assertEqual(status(self.corner(142, 0)), [PASS, PASS])  # she kept her speed, nothing was allowed

    def test_a_pivot_that_takes_too_long_is_a_snag(self):
        for fps in (30, 60, 120):
            for gait, limit in (("jog", 0.50), ("sprint", 0.68)):
                found = self.corner(142, limit + 0.1, fps, gait)
                self.assertEqual(found[1].status, FAIL, (fps, gait))
                self.assertIn("end of an allowed pivot", found[1].note)
        self.assertEqual(self.corner(142, 0.55)[1].status, FAIL)  # 0.05 s over: no second grace at its end

    def test_a_smaller_corner_allows_nothing(self):
        self.assertEqual(status(self.corner(109, 0.4)), [PASS, FAIL])
        # She overshoots a 109 degree corner and the command swings 132 degrees to get back. The route did not ask for it.
        self.assertEqual(status(self.corner(109, 0.4, commanded=132)), [PASS, FAIL])

    def test_a_pivot_nobody_asked_for_is_a_snag(self):
        self.assertEqual(status(self.corner(142, 0.4, commanded=0)), [PASS, FAIL])
        self.assertEqual(status(self.corner(142, 0.4, commanded=100)), [PASS, FAIL])

    def test_one_pivot_for_each_corner(self):
        """The command swings there, back and there again at the same corner. Only the first swing is allowed."""
        log = make(5, events=((0.0, "route_begin"), (4.9, "route_done")), forward=1, setSpeed=380,
                   camYaw=lambda t: 142 if 2 < t < 3 or t > 4 else 0, x=760,
                   vx=lambda t: 100 if 2 < t < 2.4 or 4 < t < 4.4 else 380)
        found = rules.snagging(log, "x", [[0, 0, 0], [760, 0, 0], [50, 554, 0]])
        self.assertEqual(status(found), [PASS, FAIL, RECORDED])
        self.assertGreater(found[1].time, 4.0)

    def test_the_angle_and_the_times_come_from_the_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "HeroMovement.json"
            config = json.loads(rules.MOVEMENT_JSON.read_text(encoding="utf-8"))
            with mock.patch.object(rules, "MOVEMENT_JSON", other):
                self.assertEqual(status(rules.apply("snagging", make(5, events=ROUTE, speed_x=380),
                                                    {"subject": "x", "route": [[0, 0]] * 3})), [BLOCKED])
                other.write_text(json.dumps({**config, "pivotMinAngleDeg": 150}), encoding="utf-8")
                self.assertEqual(self.corner(142, 0.4)[1].status, FAIL)

    def test_leaving_the_ground_fails_a_door_or_stair(self):
        log = make(5, events=ROUTE, speed_x=380, grounded=lambda t: not 2 < t < 2.05)
        self.assertEqual(status(rules.walkway(log, "x")), [PASS, FAIL])

    def test_furniture(self):
        def push(x, held=2.2, **more):
            return rules.furniture(make(4, events=[(0.5, "key_move"), (0.5 + held, "key_release")], x=x,
                                        names=["Furniture:SM_Stool:A", "Structure:P:A"], **{"floor": 1, **more}),
                                   "stool", [300, 0])

        def past(t):
            return min(1200, 380 * max(0, t - 0.5))

        def stopped(t):
            return min(240, past(t))
        self.assertEqual(status(push(past, y=lambda t: 60 if 200 < past(t) < 400 else 0)), [PASS])  # steers round it
        met = push(stopped, blocker=lambda t: 0 if t > 1.2 else -1)
        self.assertEqual((met[0].status, met[0].note), (PASS, "met it"))
        self.assertEqual(status(push(past, z=lambda t: 0.09 * past(t))), [PASS])  # a sloping street is not a lift
        self.assertEqual(status(push(past, floor=lambda t: 0 if 280 < past(t) < 320 else 1)), [FAIL])
        self.assertEqual(status(push(stopped, floor=lambda t: 0 if t > 2 else 1, z=lambda t: 45 if t > 2 else 0)), [FAIL])
        self.assertEqual(status(push(past, z=lambda t: 30 if 250 < past(t) < 350 else 0)), [FAIL])  # up on its edge
        self.assertEqual(status(push(lambda t: min(150, past(t)))), [BLOCKED])
        self.assertEqual(status(push(past, held=1.5)), [BLOCKED])

    def test_walk_toggle(self):
        def run(on, speed):
            return status(rules.walk_toggle(make(4, events=[(0.1, "key_walk")], forward=1, walkOn=on, speed_x=speed), "x"))
        self.assertEqual(run(1, 140), [PASS])
        self.assertEqual(run(0, 140), [FAIL])
        self.assertEqual(run(1, 380), [FAIL])

    def leap(self, fps, height=55.0, air=0.67, presses=(), again=None):
        off, fall = 1.0, 8 * height / air ** 2

        def z(t):
            into = t - off
            return max(0.0, height - fall / 2 * (into - air / 2) ** 2) if 0 < into < air else 0.0
        began = [off + 0.5 / fps, *([again] if again else [])]
        return make(3, fps, [(when, "key_jump") for when in presses], z=z,
                    grounded=lambda t: not off < t < off + air - 1e-9,
                    jumpStarted=lambda t: any(0 <= t - when < 1 / fps - 1e-9 for when in began))

    def test_jump(self):
        for fps in (30, 60, 120):
            self.assertEqual(status(rules.jump(self.leap(fps))), [PASS, PASS], fps)
            self.assertEqual(status(rules.jump(self.leap(fps, height=60))), [FAIL, PASS], fps)
            self.assertEqual(status(rules.jump(self.leap(fps, air=0.72))), [PASS, FAIL], fps)

    def test_early_press(self):
        held = self.leap(60, presses=[1.60], again=1.0 + 0.67 + 0.01)
        self.assertEqual(status(rules.jump_window(held, "early")), [PASS])
        self.assertEqual(status(rules.jump_window(self.leap(60, presses=[1.60]), "early")), [FAIL])
        self.assertEqual(status(rules.apply("jump_window", self.leap(60, presses=[1.2]), {"kind": "early"})), [BLOCKED])

    def test_late_press(self):
        def step_off(jumps):
            return make(3, events=[(1.05, "key_jump")], grounded=lambda t: t < 1.0,
                        jumpStarted=lambda t: jumps and 1.06 < t < 1.07)
        self.assertEqual(status(rules.jump_window(step_off(True), "late")), [PASS])
        self.assertEqual(status(rules.jump_window(step_off(False), "late")), [FAIL])

    def test_input_delay_is_only_recorded(self):
        found = rules.input_delay(make(2, events=[(1.0, "key_move")], speed_x=lambda t: 380 if t > 1.03 else 0), "jog")
        self.assertEqual(status(found), [RECORDED])
        self.assertEqual(found[0].numbers["frames"], 2)

    def test_the_jump_windows_end_where_they_should(self):
        def early(gap, jumps, fps=120):
            land = 1.67
            return status(rules.apply("jump_window", self.leap(fps, presses=[land - gap], again=land + 0.01 if jumps else None),
                                      {"kind": "early"}))

        def late(gap, jumps, fps=120):
            return status(rules.apply("jump_window", make(
                3, fps, [(1.0 + gap, "key_jump")], grounded=lambda t: t < 1.0 + 0.5 / fps,
                jumpStarted=lambda t: jumps and 1.0 + gap < t < 1.0 + gap + 1.5 / fps), {"kind": "late"}))
        for window, limit in ((early, 0.15), (late, 0.10)):
            self.assertEqual(window(limit - 0.03, True), [PASS])
            self.assertEqual(window(limit - 0.03, False), [FAIL])
            self.assertEqual(window(limit, True), [BLOCKED])            # within a frame of the end nothing is decided
            self.assertEqual(window(limit + 0.06, False), [PASS])       # refused, as it has to be
            self.assertEqual(window(limit + 0.06, True), [FAIL])        # a window that never closes
            self.assertEqual(window(limit + 0.06, True, 30), [BLOCKED])  # one frame is too long to say

    def test_an_exact_match_prints_the_stair_and_not_the_first_frame(self):
        log = make(5, events=ROUTE, stairs=lambda t: 1 < t < 4, tread=30, setSpeed=140,
                   speed_x=lambda t: 0 if t < 0.5 else 60 if 1 < t < 4 else 140)
        found = rules.walkway(log, "x", True)[2]
        self.assertEqual((found.status, round(found.value)), (PASS, 60))
        self.assertIn("60 cm/s", found.limit)

    def test_water_return(self):
        def fall(back_x=200.0, back_y=0.0, spent=0.5, inland=200.0, again=False, height=190.0):
            """Off a pier that ends at 0 and runs inland along +x. She leaves it at 1.0 s and is wet at 1.6 s."""
            def x(t):
                if t <= 1:
                    return 380 * (1 - t)
                return -150 * (t - 1) if t < 1.6 + spent else back_x + inland * max(0, min(1, t - 4))

            def z(t):
                return 190.0 if t <= 1 else height if t >= 1.6 + spent else 190 - 317 * min(0.6, t - 1)
            log = make(6, events=[(4.0, "away")], x=x, y=lambda t: back_y if t >= 1.6 + spent else 0, z=z,
                       rescues=lambda t: int(t >= 1.6 + spent) + int(again and t > 5),
                       grounded=lambda t: t <= 1 or t >= 1.6 + spent)
            return status(rules.water_return(log, 0.0, [0, 0, 190], [3000, 0, 200], 400))
        self.assertEqual(fall(), [PASS] * 4)
        self.assertEqual(fall(spent=1.3), [FAIL, PASS, PASS, PASS])
        self.assertEqual(fall(back_x=60), [PASS, FAIL, PASS, PASS])               # too near the end
        self.assertEqual(fall(back_y=150), [PASS, FAIL, PASS, PASS])              # too near the side
        self.assertEqual(fall(back_x=1500), [PASS, PASS, FAIL, PASS])
        self.assertEqual(fall(inland=-150), [PASS, PASS, PASS, FAIL])             # the key leads back to the water
        self.assertEqual(fall(inland=0), [PASS, PASS, PASS, FAIL])                # no control
        self.assertEqual(fall(again=True), [PASS, PASS, PASS, FAIL])
        self.assertEqual(fall(height=100), [FAIL])                                # never on level ground
        dry = make(5, grounded=lambda t: t < 1, z=190, events=[(4, "away")])
        self.assertEqual(status(rules.apply("water_return", dry, dict(water=0, end=[0, 0, 190], quay=[3000, 0, 200],
                                                                      width=400))), [BLOCKED])

    def test_fall_lands(self):
        def drop(floor, runs):
            return status(rules.fall_lands(make(4, grounded=lambda t: not 0.2 < t < 1, z=lambda t: floor if t > 1 else 300,
                                                vx=lambda t: runs if t > 3 else 0), 0))
        self.assertEqual(drop(0, 380), [PASS])
        self.assertEqual(drop(-200, 380), [FAIL])
        self.assertEqual(drop(0, 0), [FAIL])


class Camera(unittest.TestCase):
    def frame(self, distance=350.0, width=2560, height=1440):
        aspect = width / height
        (hx, hy), (fx, fy) = (rules.on_screen(aspect, h, distance) for h in (168, 0))
        log = make(3, distance=distance, headX=hx, headY=hy, footX=fx, footY=fy)
        log.width, log.height = width, height
        return log

    def test_the_worked_out_frame_matches_the_baseline(self):
        for aspect, centre in ((16 / 9, 0.36), (21 / 9, 0.394)):
            (hx, hy), (fx, fy) = rules.on_screen(aspect, 168), rules.on_screen(aspect, 0)
            self.assertAlmostEqual((hx + fx) / 2, centre, delta=0.002)
            # The table says 56%, which leaves out the 3 degree tilt. Projecting the same pose gives 54.5%.
            self.assertAlmostEqual(fy - hy, 168 / 350 / (2 * rules.HALF_HEIGHT), delta=0.012)
            self.assertAlmostEqual(fy - hy, 0.545, delta=0.001)

    def test_resting_frame(self):
        self.assertEqual(status(rules.resting_frame(self.frame())), [PASS] * 3)
        self.assertEqual(status(rules.resting_frame(self.frame(width=3440))), [PASS] * 3)
        self.assertEqual(status(rules.resting_frame(self.frame(distance=400)))[:2], [FAIL, FAIL])
        still_wide = self.frame()
        still_wide.width = 3440  # the sides did not extend
        self.assertEqual(rules.resting_frame(still_wide)[2].status, FAIL)

    def test_lens_and_limit(self):
        def pace(t):
            return (140, 380, 590)[int(t) % 3]
        gait = dict(gait=lambda t: 1 + int(t) % 3, setSpeed=pace, speed_x=pace)
        self.assertEqual(status(rules.steady_lens(make(4, **gait))), [PASS])
        self.assertEqual(status(rules.steady_lens(make(4, fov=lambda t: 75 + (t > 2), **gait))), [FAIL])
        run = dict(vx=380, cy=75, cz=0)  # vx alone, so that she stays where the lens is measured from
        self.assertEqual(status(rules.limit(make(2, cx=-590, **run))), [PASS])
        self.assertEqual(status(rules.limit(make(2, cx=-600, **run))), [FAIL])
        for idle in (dict(vx=0), dict(vx=380, setSpeed=590)):  # standing, or never up to the sprint that was asked for
            self.assertEqual(status(rules.apply("limit", make(2, cx=-590, **{**run, **idle}), {})), [BLOCKED])
        self.assertEqual(status(rules.apply("steady_lens", make(4, **{**gait, "speed_x": 0}), {})), [BLOCKED])

    def test_hands_off(self):
        both = dict(stairs=1, rise=lambda t: 16 if t < 2 else -16, events=ROUTE)
        self.assertEqual(status(rules.hands_off(make(5, **both))), [PASS, PASS])
        self.assertEqual(status(rules.hands_off(make(5, camYaw=lambda t: 0.1 * t, **both))), [PASS, PASS])
        self.assertEqual(status(rules.hands_off(make(5, camYaw=lambda t: 2 * t, **both))), [PASS, FAIL])
        self.assertEqual(status(rules.apply("hands_off", make(5, lookX=1, **both), {})), [BLOCKED])
        one_way = {**both, "rise": 16}
        self.assertEqual(status(rules.apply("hands_off", make(5, **one_way), {})), [BLOCKED])

    def test_mouse_wins(self):
        def run(until):
            return status(rules.mouse_wins(make(4, lookX=lambda t: 1 if t > 2 else 0, autoTurn=lambda t: 1 < t <= until,
                                                camYaw=lambda t: max(0, t - 2) * 60 * 0.14)))
        self.assertEqual(run(2.0), [PASS])
        self.assertEqual(run(2.1), [FAIL])
        self.assertEqual(status(rules.apply("mouse_wins", make(4, lookX=1), {})), [BLOCKED])

    def test_same_path(self):
        def logs(drift):
            return {fps: make(3, fps, x=lambda t: 200 * t, cx=lambda t: 200 * t + drift * fps / 30, cy=0, cz=0)
                    for fps in (30, 60, 120)}
        self.assertEqual(status(rules.same_path(logs(0))), [PASS, PASS])
        self.assertEqual(status(rules.same_path(logs(1))), [PASS, FAIL])
        with self.assertRaises(rules.BadLog):
            rules.same_path({30: make(3, 30), 60: make(3, 60)})
        with self.assertRaisesRegex(rules.BadLog, "less than 5 m"):
            rules.same_path({fps: make(3, fps) for fps in (30, 60, 120)})

    def cross(self, **more):
        def x(t):
            return -500 + 1000 * (t / 2.5 if t < 2.5 else 2 - t / 2.5)
        return make(5, events=ROUTE, x=x, cx=lambda t: x(t) - (350 if t < 2.5 else -350), cy=0, cz=160,
                    **{"lensDry": 1, "heroDry": 1, **more})

    def test_threshold(self):
        box = [0, -300, -10, 1000, 300, 300, 0, 0, 0]
        self.assertEqual(status(rules.threshold(self.cross(), box)), [PASS] * 3)
        self.assertEqual(status(rules.threshold(self.cross(lensDry=0), box)), [PASS, PASS, FAIL])
        wall = self.cross(names=["Structure:SM_House:A"], lensIn=lambda t: 0 if 1 < t < 1.02 else -1)
        self.assertEqual(status(rules.threshold(wall, box)), [PASS, FAIL, PASS])

    def test_corner(self):
        turned = dict(events=[(0.5, "turn_begin"), (4.6, "turn_end")], headX=0.4, headY=0.2, footX=0.4, footY=1.4,
                      camYaw=lambda t: 90 * t, vx=lambda t: 140 * (t < 0.3))

        def orbit(radius, **more):
            return make(5, cx=lambda t: -radius(t) * math.cos(math.radians(90 * t)),
                        cy=lambda t: -radius(t) * math.sin(math.radians(90 * t)), cz=160, **{**turned, **more})
        self.assertEqual(status(rules.corner(orbit(lambda t: 200), "x")), [PASS, PASS])
        self.assertEqual(status(rules.corner(orbit(lambda t: 200 if t < 2 else 60), "x")), [PASS, PASS])
        self.assertEqual(status(rules.corner(orbit(lambda t: 60 if t < 2 else 200), "x")), [PASS, FAIL])
        hidden = dict(names=["Structure:SM_House:A"], headHiddenBy=lambda t: 0 if t > 2 else -1)
        self.assertEqual(status(rules.corner(orbit(lambda t: 200, **hidden), "x")), [FAIL, PASS])
        self.assertEqual(status(rules.corner(orbit(lambda t: 200, opacity=0.5, **hidden), "x")), [PASS, PASS])
        self.assertEqual(status(rules.corner(orbit(lambda t: 200, headY=-1.0), "x")), [FAIL, PASS])
        self.assertEqual(status(rules.apply("corner", orbit(lambda t: 200, vx=0), {"subject": "x"})), [BLOCKED])

    def test_pumping(self):
        stops = [(when + i, name) for i in range(10) for when, name in ((0.5, "key_move"), (1.0, "key_release"))]
        going = dict(events=stops, vx=lambda t: 380 * (0.5 < t % 1))
        calm = make(12, **going, cx=lambda t: -350 - 50 * (t < 10.2), cy=0)
        self.assertEqual(status(rules.pumping(calm, "x")), [PASS])
        self.assertEqual(status(rules.apply("pumping", make(12, events=stops), {"subject": "x"})), [BLOCKED])
        busy = make(12, **going, cx=lambda t: -350 - 30 * math.sin(2 * math.pi * t), cy=0)
        self.assertEqual(status(rules.pumping(busy, "x")), [FAIL])

    def test_pictures_are_never_passed_by_a_script(self):
        self.assertEqual(status(rules.framing(make(2, events=[(1.0, "shot")]), 3.5)), [REVIEW])
        self.assertEqual(status(rules.framing(make(2, events=[(1.0, "shot")]), 6)), [BLOCKED])
        far = make(2, events=[(1.0, "shot")], cx=-595.3, cy=75, cz=160)
        self.assertEqual(status(rules.apply("framing", far, {"metres": 6, "test_only": True})), [BLOCKED])
        far.test_distance = 600.0
        found = rules.framing(far, 6, test_only=True)
        self.assertEqual(status(found), [REVIEW])
        self.assertIn("Test-only", found[0].note)


if __name__ == "__main__":
    unittest.main()
