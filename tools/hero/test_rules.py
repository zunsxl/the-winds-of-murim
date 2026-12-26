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


def make(seconds, fps=60, events=(), names=(), survey=(), **columns):
    """A hero standing in the open, with the given columns replaced. A value may be a function of time. `survey` lists
    the flights of the city around her."""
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
    log = telemetry.Log(data)
    log.survey = list(survey)
    return log


def flight(start, end, tread, climb=0.0, name="F"):
    """Steps along x, 4 m wide. The first riser is at `start`, whichever way it climbs."""
    foot, head = ((start, 0, 0), (end, 0, climb)) if climb >= 0 else ((end, 0, 0), (start, 0, -climb))
    return {"name": name, "kind": "public", "foot": foot, "head": head, "width": 400, "tread": tread}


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

    def contact(self, params=None, survey=(), events=(), **more):
        """A jog. The feet are drawn where `more` puts them."""
        log = make(3, survey=survey, events=events, **{"gait": 2, "speed_x": 380, **feet(3), **more})
        return rules.apply("foot_contact", log, {"subject": "x", "gaits": ["jog"], **(params or {})})

    @staticmethod
    def into(t):
        """Time since the left foot came down, at three steps a second. It is planted for 0.267 s."""
        return (t * 1.5) % 1 / 1.5

    def lift(self, height, when=lambda t: True, far=20.0):
        """The left foot is taken up half way through its plant and put down again further on, all while planted."""
        def moved(t):
            return max(0.0, min(1.0, (self.into(t) - 0.10) / 0.08)) if self.into(t) < 0.4 / 1.5 and when(t) else 0.0
        return dict(lz=lambda t: height * (0 < moved(t) < 1), lx=lambda t: (t - self.into(t)) * 380 + far * moved(t))

    def test_foot_contact(self):
        """Results: slip, early steps, down in time, held, and what each gait held."""
        self.assertEqual(status(self.contact()), [PASS] * 4 + [RECORDED])
        self.assertEqual(status(self.contact(**feet(3, slide=10))), [PASS] * 4 + [RECORDED])
        self.assertEqual(status(self.contact(**feet(3, slide=20))), [FAIL, PASS, PASS, PASS, RECORDED])
        self.assertTrue(all(r.shown for r in self.contact()[:4]))
        self.assertEqual(status(self.contact(leftScore=0, rightScore=0)), [BLOCKED])
        self.assertEqual(status(self.contact(leftScore=float("nan"))), [BLOCKED])

    def test_a_planted_foot_without_a_floor_is_blocked(self):
        found = self.contact(leftFloor=lambda t: float("nan") if 1.40 < t < 1.42 else 0.0)
        self.assertEqual(status(found), [BLOCKED])
        self.assertIn("no floor under a planted foot", found[0].note)
        in_the_air = lambda t: float("nan") if self.into(t) > 0.3 else 0.0
        self.assertEqual(self.contact(leftFloor=in_the_air)[0].status, PASS)

    def test_a_foot_pulled_along_low_slips_whatever_the_flags_say(self):
        for held in (0, 1):
            low = self.contact(**self.lift(1.9), leftDown=lambda t: held * (self.into(t) < 0.4 / 1.5))
            self.assertEqual(status(low)[:2], [FAIL, PASS], held)
            high = self.contact(**self.lift(2.1), leftDown=lambda t: held * (self.into(t) < 0.4 / 1.5))
            self.assertEqual(status(high)[:2], [PASS, FAIL], held)  # that is a step, and a steady jog allows none
        self.assertIn("left at ", high[1].note)

    def test_one_early_step_for_each_foot_in_a_turn(self):
        turn_at = 1.0
        turn = dict(events=[(0.1, "key_move"), (turn_at, "key_move")], facing=lambda t: 90 * (t > turn_at))
        once = self.lift(6.0, lambda t: 1.33 < t < 1.6)
        self.assertEqual(status(self.contact({"turned": 90}, **turn, **once))[:2], [PASS, PASS])
        twice = self.lift(6.0, lambda t: 1.33 < t < 2.3)
        self.assertEqual(status(self.contact({"turned": 90}, **turn, **twice))[:2], [PASS, FAIL])
        for elsewhere in (lambda t: t < 0.95, lambda t: t > 2.6):  # in the steady run before it, or long after
            self.assertEqual(status(self.contact({"turned": 90}, **turn, **self.lift(6.0, elsewhere)))[:2], [PASS, FAIL])
        self.assertEqual(status(self.contact(**once))[:2], [PASS, FAIL])  # the same step without a turn

    def test_an_early_step_into_the_first_flight(self):
        def go(start):
            step = self.lift(6.0, lambda t: 0.6 < t < 0.95)
            return self.contact(survey=[flight(start, 3000, 29.5)], stairs=1, setSpeed=380, **{
                **step, "speed_x": lambda t: 0 if t < 0.5 else 177})
        self.assertEqual(status(go(60))[:2], [PASS, PASS])
        self.assertEqual(status(go(300))[:2], [PASS, FAIL])  # three metres off is no longer straight into it

    def test_a_slip_after_the_hold_is_lost_is_measured(self):
        """The leg runs out of reach half way through the plant, the solver lets go and the foot slides on."""
        slip = dict(leftDown=lambda t: self.into(t) < 0.12, leftOutOfReach=lambda t: 0.12 <= self.into(t) < 0.4 / 1.5,
                    lx=lambda t: (t - self.into(t)) * 380 + max(0.0, self.into(t) - 0.12) * 100, leftFloor=-1.0)
        found = self.contact(**slip)
        self.assertEqual(status(found), [FAIL, PASS, PASS, FAIL, RECORDED])
        self.assertIn("left let go longest at", found[3].note)
        self.assertGreater(found[4].numbers["outOfReach"], 0.2)
        self.assertAlmostEqual(found[4].numbers["aboveFloorMost"], 1.0)

    def test_the_held_share_has_a_limit(self):
        def held(share, params=None, **more):
            return self.contact(params, leftDown=lambda t: self.into(t) < share * 0.4 / 1.5, **more)[3].status
        turn = dict(events=[(0.1, "key_move"), (1.0, "key_move")], facing=lambda t: 90 * (t > 1))
        self.assertEqual([held(0.95), held(0.85), held(0.85, {"turned": 90}, **turn), held(0.7, {"turned": 90}, **turn)],
                         [PASS, FAIL, PASS, FAIL])

    def test_a_foot_still_in_the_air_when_its_plant_begins(self):
        found = self.contact(lz=lambda t: 5.0 if self.into(t) < 0.03 else 0.0)
        self.assertEqual(status(found)[:3], [PASS, PASS, FAIL])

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
        self.assertEqual(status(found), [PASS] * 4 + [RECORDED] * 3)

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
        self.assertEqual(run(1.0, 0.5), [PASS, PASS, PASS])
        self.assertEqual(run(0.85, 0.5), [PASS, PASS, PASS])
        self.assertEqual(run(0.5, 0.1), [PASS, PASS, PASS])
        self.assertEqual(run(0.5, 0.15), [PASS, FAIL, PASS])
        stuck = (*ROUTE[:2], (3.0, "route_stuck"))
        self.assertEqual(run(1.0, 0.0, stuck), [FAIL, PASS, PASS])

    def test_the_first_snag_is_named(self):
        found = rules.snagging(make(5, events=ROUTE, names=["Structure:SM_Quay:A"], blocker=lambda t: 0 if t > 2 else -1,
                                    speed_x=lambda t: 0 if 2 < t < 2.5 else 380), "x")[1]
        self.assertIn("SM_Quay", found.note)
        self.assertAlmostEqual(found.time, 2.017, places=2)

    def test_stairs_change_the_set_speed(self):
        def climb(speed, **more):
            return make(5, events=ROUTE, **{"stairs": 1, "tread": 29.5, "speed_x": speed,
                                            "survey": [flight(-500, 3000, 29.5)], **more})
        self.assertEqual(status(rules.snagging(climb(177), "x")), [PASS] * 3)
        self.assertEqual(status(rules.walkway(climb(177), "x", True)), [PASS] * 5)
        self.assertEqual(status(rules.walkway(climb(200), "x", True)), [PASS] * 4 + [FAIL])
        flat = rules.walkway(make(5, events=ROUTE, speed_x=380), "x", True)
        self.assertEqual(status(flat), [PASS, PASS, PASS, FAIL])  # the walk never went over a flight at all

    def test_flat_ground_misread_as_stairs(self):
        """Reviewer's log: 120 cm/s on a street, because she reads treads of 20 cm that are not there."""
        found = rules.snagging(make(5, events=ROUTE, stairs=1, tread=20, speed_x=lambda t: 380 if t < 1 else 120), "x")
        self.assertEqual(status(found), [PASS, FAIL, FAIL])
        beside = [flight(5000, 6000, 20)]
        self.assertEqual(status(rules.snagging(make(5, events=ROUTE, stairs=1, tread=20, speed_x=120, survey=beside), "x")),
                         [PASS, FAIL, FAIL])

    def test_treads_misread_as_deeper(self):
        """Reviewer's log: 29.5 cm treads read as 45 and taken at 270 cm/s. The city says 177."""
        log = make(5, events=ROUTE, stairs=1, tread=45, speed_x=270, survey=[flight(-500, 3000, 29.5)])
        found = rules.walkway(log, "x", True)
        self.assertEqual(status(found), [PASS] * 4 + [FAIL])
        self.assertIn("177 cm/s", found[4].limit)

    def test_a_flight_that_comes_and_goes(self):
        """Reviewer's log: a long flight read on and off every 0.7 s left no rows to judge."""
        def on(t):
            return int(t / 0.7) % 2 == 0
        log = make(5, events=ROUTE, stairs=on, tread=29.5, survey=[flight(-500, 3000, 29.5)],
                   speed_x=lambda t: 177 if on(t) else 380)
        self.assertEqual(status(rules.walkway(log, "x", True)), [PASS, PASS, PASS, FAIL, FAIL])
        steady = make(5, events=ROUTE, stairs=on, speed_x=177, survey=[flight(-500, 3000, 29.5)])
        self.assertEqual(status(rules.walkway(steady, "x", True)), [PASS, PASS, PASS, FAIL, PASS])
        blink = make(5, events=ROUTE, stairs=lambda t: not 2 < t < 2.05, speed_x=177, survey=[flight(-500, 3000, 29.5)])
        self.assertEqual(status(rules.walkway(blink, "x", True)), [PASS] * 5)

    def test_a_porch_is_judged_although_it_is_short(self):
        def porch(speed, reads=True):
            def on(t):
                return 760 <= 380 * min(t, 2) + speed * max(0, min(t - 2, 62 / speed)) < 822
            return status(rules.walkway(make(
                5, events=ROUTE, survey=[flight(760, 822, 31)], stairs=lambda t: reads and on(t),
                speed_x=lambda t: speed if on(t) else 380), "x", True))
        self.assertEqual(porch(300), [PASS] * 5)  # on the way from 380 to the stair speed of 186
        self.assertEqual(porch(300, reads=False), [PASS, PASS, PASS, FAIL, PASS])
        self.assertEqual(porch(120), [PASS] * 4 + [FAIL])
        self.assertEqual(porch(460), [PASS] * 4 + [FAIL])

    def off_a_stair(self, speed, fps=60, stairs=lambda t: t < 2, tread=20.7):
        """A sprint off a flight at 2 s: the set speed jumps from 233 to 590."""
        return status(rules.snagging(make(4, fps, events=ROUTE[:2] + ((3.9, "route_done"),), setSpeed=590, tread=tread,
                                          stairs=stairs, speed_x=speed, survey=[flight(-500, 466, tread)]), "x"))[1]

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
        log = make(4, 30, events=ROUTE[:2] + ((3.9, "route_done"),), stairs=lambda t: t < 2, tread=38.4, speed_x=speed,
                   survey=[flight(-500, 464, 38.4)])
        self.assertEqual(status(rules.snagging(log, "x")), [PASS] * 3)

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
                                   stairs=lambda t: t < 2, speed_x=snag(2.0, 0.2, 0),
                                   survey=[flight(-500, 466, 20.7)]), "x")[1]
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
                self.assertEqual(status(found), [PASS, PASS, PASS, RECORDED], (fps, gait))
                self.assertRegex(found[3].note, rf"^pivot at \(\d+, 0\), 0\.\d\d s of {limit:.2f} s allowed$")
        self.assertEqual(status(self.corner(142, 0)), [PASS] * 3)  # she kept her speed, nothing was allowed

    def test_a_pivot_that_takes_too_long_is_a_snag(self):
        for fps in (30, 60, 120):
            for gait, limit in (("jog", 0.50), ("sprint", 0.68)):
                found = self.corner(142, limit + 0.1, fps, gait)
                self.assertEqual(found[1].status, FAIL, (fps, gait))
                self.assertIn("end of an allowed pivot", found[1].note)
        self.assertEqual(self.corner(142, 0.55)[1].status, FAIL)  # 0.05 s over: no second grace at its end

    def test_a_smaller_corner_allows_nothing(self):
        self.assertEqual(status(self.corner(109, 0.4)), [PASS, FAIL, PASS])
        # She overshoots a 109 degree corner and the command swings 132 degrees to get back. The route did not ask for it.
        self.assertEqual(status(self.corner(109, 0.4, commanded=132)), [PASS, FAIL, PASS])

    def test_a_pivot_nobody_asked_for_is_a_snag(self):
        self.assertEqual(status(self.corner(142, 0.4, commanded=0)), [PASS, FAIL, PASS])
        self.assertEqual(status(self.corner(142, 0.4, commanded=100)), [PASS, FAIL, PASS])

    def test_one_pivot_for_each_corner(self):
        """The command swings there, back and there again at the same corner. Only the first swing is allowed."""
        log = make(5, events=((0.0, "route_begin"), (4.9, "route_done")), forward=1, setSpeed=380,
                   camYaw=lambda t: 142 if 2 < t < 3 or t > 4 else 0, x=760,
                   vx=lambda t: 100 if 2 < t < 2.4 or 4 < t < 4.4 else 380)
        found = rules.snagging(log, "x", [[0, 0, 0], [760, 0, 0], [50, 554, 0]])
        self.assertEqual(status(found), [PASS, FAIL, PASS, RECORDED])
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

    def leap(self, fps, height=55.0, air=0.67, presses=(1.0,), again=None, late=0):
        """Off the ground right after 1.0 s. As in the game she falls 2.15 cm past the level she left before the body
        rests, stands on it from the next frame and is called grounded `late` frames after that."""
        off, fall = 1.0, 8 * height / air ** 2
        landed = off + air / 2 + math.sqrt(2 * (height + 2.15) / fall)
        stands = math.ceil(landed * fps - 1e-6) / fps

        def z(t):
            return height - fall / 2 * (t - off - air / 2) ** 2 if off < t < stands - 1e-6 else 0.0
        began = [off + 0.5 / fps, *([again] if again else [])]
        return make(3, fps, [(when, "key_jump") for when in presses], z=z,
                    grounded=lambda t: not off < t < stands + late / fps - 1e-6,
                    jumpStarted=lambda t: any(0 <= t - when < 1 / fps - 1e-9 for when in began))

    def test_jump(self):
        for fps in (30, 60, 120):
            self.assertEqual(status(rules.jump(self.leap(fps))), [PASS] * 3, fps)
            self.assertEqual(status(rules.jump(self.leap(fps, height=60))), [FAIL, PASS, PASS], fps)
            for air, found in ((0.70, PASS), (0.71, FAIL), (0.64, PASS), (0.63, FAIL)):  # 5% is 0.637 to 0.703
                self.assertEqual(status(rules.jump(self.leap(fps, air=air))), [PASS, found, PASS], (fps, air))

    def test_the_air_time_is_read_between_frames(self):
        """PT-43 at 120 fps: her feet are back after 0.6700 s and 82 airborne frames say 0.683."""
        for fps in (30, 60, 120):
            for late in (0, 1):
                _, air, flag = rules.jump(self.leap(fps, late=late))
                self.assertEqual((air.status, flag.status), (PASS, PASS), (fps, late))
                self.assertAlmostEqual(air.value, 0.67, delta=0.002)
                self.assertTrue(air.shown and flag.shown)  # both are printed when they pass
        log = self.leap(120, late=1)
        self.assertEqual(round((log["grounded"] < 0.5).sum()), 82)  # the very log that failed
        self.assertEqual(rules.jump(log)[2].value, 2)

    def test_a_late_flag_fails_on_its_own(self):
        for fps in (30, 60, 120):
            found = rules.jump(self.leap(fps, late=3))
            self.assertEqual(status(found), [PASS, PASS, FAIL], fps)
        # 6% too long, and the flag agrees with it to the frame
        self.assertEqual(status(rules.jump(self.leap(120, air=0.7102))), [PASS, FAIL, PASS])
        self.assertEqual(status(rules.apply("jump", self.leap(60, presses=()), {})), [BLOCKED])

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
        log = make(5, events=ROUTE, stairs=lambda t: 1 < t < 4, tread=30, setSpeed=140, survey=[flight(71, 249, 30)],
                   speed_x=lambda t: 0 if t < 0.5 else 60 if 1 < t < 4 else 140)
        found = rules.walkway(log, "x", True)[4]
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
    def frame(self, distance=350.0, width=2560, height=1440, **more):
        aspect = width / height
        (hx, hy), (fx, fy) = (rules.on_screen(aspect, h, distance) for h in (168, 0))
        log = make(3, distance=distance, headX=hx, headY=hy, footX=fx, footY=fy, **more)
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
        self.assertEqual(status(rules.resting_frame(self.frame())), [PASS] * 5)
        self.assertEqual(status(rules.resting_frame(self.frame(width=3440))), [PASS] * 5)
        self.assertEqual(status(rules.resting_frame(self.frame(distance=400)))[:2], [FAIL, FAIL])
        still_wide = self.frame()
        still_wide.width = 3440  # the sides did not extend
        self.assertEqual(rules.resting_frame(still_wide)[2].status, FAIL)

    def test_a_perfect_frame_that_nobody_can_see(self):
        """The numbers say where she would be. A wall in front of her or a faded hero is no resting frame."""
        wall = dict(names=["Structure:SM_House:A"])
        self.assertEqual(status(rules.resting_frame(self.frame(headHiddenBy=0, **wall))), [PASS] * 3 + [FAIL, PASS])
        self.assertEqual(status(rules.resting_frame(self.frame(opacity=0.0))), [PASS] * 3 + [FAIL, PASS])
        self.assertEqual(status(rules.resting_frame(self.frame(lensIn=0, **wall))), [PASS] * 4 + [FAIL])

    def test_every_camera_check_fails_with_the_lens_in_a_wall(self):
        """Reviewer's log: a wall around the lens on every frame, and everything else in order."""
        wall = dict(names=["Structure:SM_House:A"], lensIn=0)
        self.assertEqual(status(rules.limit(make(2, vx=380, **wall))), [PASS, FAIL])
        turned = dict(lookX=lambda t: 1 if t > 2 else 0, autoTurn=lambda t: 1 < t <= 2, camYaw=lambda t: max(0, t - 2) * 8.4)
        self.assertEqual(status(rules.mouse_wins(make(4, **turned, **wall))), [PASS, FAIL])
        walked = {fps: make(3, fps, speed_x=380, **wall) for fps in (30, 60, 120)}
        self.assertEqual(status(rules.same_path(walked))[-3:], [FAIL] * 3)
        self.assertEqual(status(self.corner_turn(**wall)), [PASS, FAIL, PASS, PASS])
        for name in ("Foliage:SM_Bush:A", "Furniture:SM_Stool:A"):  # these may pass the lens
            self.assertEqual(status(rules.limit(make(2, vx=380, names=[name], lensIn=0))), [PASS, PASS])

    def test_lens_and_limit(self):
        def pace(t):
            return (140, 380, 590)[int(t) % 3]
        gait = dict(gait=lambda t: 1 + int(t) % 3, setSpeed=pace, speed_x=pace)
        self.assertEqual(status(rules.steady_lens(make(4, **gait))), [PASS])
        self.assertEqual(status(rules.steady_lens(make(4, fov=lambda t: 75 + (t > 2), **gait))), [FAIL])
        run = dict(vx=380, cy=75, cz=0)  # vx alone, so that she stays where the lens is measured from
        self.assertEqual(status(rules.limit(make(2, cx=-590, **run))), [PASS, PASS])
        self.assertEqual(status(rules.limit(make(2, cx=-600, **run))), [FAIL, PASS])
        for idle in (dict(vx=0), dict(vx=380, setSpeed=590)):  # standing, or never up to the sprint that was asked for
            self.assertEqual(status(rules.apply("limit", make(2, cx=-590, **{**run, **idle}), {})), [BLOCKED])
        self.assertEqual(status(rules.apply("steady_lens", make(4, **{**gait, "speed_x": 0}), {})), [BLOCKED])

    def hands(self, climb=200, **more):
        """A walk of 5 s over one flight, up or down, without a hand on the mouse."""
        up = climb > 0
        return make(5, **{"events": ROUTE, "x": lambda t: 200 * t, "stairs": 1,
                          "z": lambda t: abs(climb) * (min(1, max(0, t - 1)) if up else 1 - min(1, max(0, t - 1))),
                          "survey": [flight(200, 400, 30, climb)], **more})

    def test_hands_off(self):
        self.assertEqual(status(rules.hands_off(self.hands())), [PASS, PASS])
        self.assertEqual(status(rules.hands_off(self.hands(camYaw=lambda t: 0.1 * t))), [PASS, PASS])
        self.assertEqual(status(rules.hands_off(self.hands(camYaw=lambda t: 2 * t))), [PASS, FAIL])
        self.assertEqual(status(rules.apply("hands_off", self.hands(lookX=1), {})), [BLOCKED])
        # Stairs that only she herself reads do not count, and neither do 83 cm treads, which are walked as level ground.
        self.assertEqual(status(rules.apply("hands_off", self.hands(survey=[]), {})), [BLOCKED])
        self.assertEqual(status(rules.apply("hands_off", self.hands(survey=[flight(200, 400, 83, 200)]), {})), [BLOCKED])

    def test_hands_off_is_judged_out_and_back(self):
        """PT-46: the way out only goes up and the way back only down, so neither log alone has stairs both ways."""
        def pair(out, back):
            return status(rules.hands_off_pair({"out": out, "back": back}))
        self.assertEqual(pair(self.hands(), self.hands(-200)), [PASS] * 5)
        self.assertEqual(pair(self.hands(), self.hands()), [PASS] * 4 + [FAIL])
        self.assertEqual(pair(self.hands(), self.hands(-200, camYaw=lambda t: 2 * t)), [PASS, PASS, PASS, FAIL, PASS])
        stuck = self.hands(-200, events=(*ROUTE[:2], (4.0, "route_stuck")))
        self.assertEqual(pair(self.hands(), stuck), [PASS, PASS, FAIL, PASS, PASS])
        with self.assertRaisesRegex(rules.BadLog, "no stairs"):
            pair(self.hands(), self.hands(survey=[]))

    def test_mouse_wins(self):
        def run(until):
            return status(rules.mouse_wins(make(4, lookX=lambda t: 1 if t > 2 else 0, autoTurn=lambda t: 1 < t <= until,
                                                camYaw=lambda t: max(0, t - 2) * 60 * 0.14)))
        self.assertEqual(run(2.0), [PASS, PASS])
        self.assertEqual(run(2.1), [FAIL, PASS])
        self.assertEqual(status(rules.apply("mouse_wins", make(4, lookX=1), {})), [BLOCKED])

    def test_same_path(self):
        def logs(drift):
            return {fps: make(3, fps, x=lambda t: 200 * t, cx=lambda t: 200 * t + drift * fps / 30, cy=0, cz=0)
                    for fps in (30, 60, 120)}
        self.assertEqual(status(rules.same_path(logs(0))), [PASS] * 5)
        self.assertEqual(status(rules.same_path(logs(1))), [PASS, FAIL, PASS, PASS, PASS])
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
        self.assertEqual(status(rules.threshold(self.cross(), box)), [PASS] * 4)
        self.assertEqual(status(rules.threshold(self.cross(lensDry=0), box)), [PASS, PASS, PASS, FAIL])
        wall = self.cross(names=["Structure:SM_House:A"], lensIn=lambda t: 0 if 1 < t < 1.02 else -1)
        self.assertEqual(status(rules.threshold(wall, box)), [PASS, FAIL, PASS, PASS])

    def corner_turn(self, radius=lambda t: 200.0, aside=lambda t: 0.0, **more):
        """The view turns round her at 90 degrees a second, with the lens this far off and this far to its side."""
        def at(t, axis):
            a = math.radians(90 * t)
            return (-radius(t) * math.cos(a) - aside(t) * math.sin(a), -radius(t) * math.sin(a) + aside(t) * math.cos(a))[axis]
        return rules.corner(make(5, **{
            "events": [(0.5, "turn_begin"), (4.6, "turn_end")], "headX": 0.4, "headY": 0.2, "footX": 0.4, "footY": 1.4,
            "camYaw": lambda t: 90 * t, "vx": lambda t: 140 * (t < 0.3), "cx": lambda t: at(t, 0), "cy": lambda t: at(t, 1),
            "cz": 150, **more}), "x")

    def test_corner(self):
        """Results: head or fade, lens clear of walls, lens outside her, lens step."""
        self.assertEqual(status(self.corner_turn()), [PASS] * 4)
        self.assertEqual(status(self.corner_turn(lambda t: 200 if t < 2 else 60)), [PASS] * 4)
        self.assertEqual(status(self.corner_turn(lambda t: 60 if t < 2 else 200)), [PASS] * 3 + [FAIL])
        self.assertEqual(status(self.corner_turn(headY=-1.0)), [FAIL, PASS, PASS, PASS])
        with self.assertRaisesRegex(rules.BadLog, "never backed"):
            self.corner_turn(vx=0)

    def test_the_fade_excuses_only_a_lens_close_to_her(self):
        """Reviewer's logs: the head out of the picture, or behind a wall, at an opacity of 0.998."""
        out = dict(headY=-1.0, opacity=0.998)
        self.assertEqual(status(self.corner_turn(**out))[0], FAIL)
        self.assertEqual(status(self.corner_turn(lambda t: 90.0, **out))[0], PASS)  # inside the 100 cm where she fades
        self.assertEqual(status(self.corner_turn(lambda t: 90.0, headY=-1.0))[0], FAIL)  # there, and not faded at all
        wall = dict(names=["Structure:SM_House:A"], headHiddenBy=lambda t: 0 if t > 2 else -1, opacity=0.998)
        for radius in (200.0, 90.0):  # a wall between lens and head is never the fade's doing
            self.assertEqual(status(self.corner_turn(lambda t: radius, **wall))[0], FAIL)

    def test_only_the_way_in_is_excused(self):
        """Reviewer's log: a lens step of any size passed if the distance shrank by a tenth of a millimetre."""
        self.assertEqual(status(self.corner_turn(lambda t: 200 if t < 2 else 199.99))[3], PASS)
        nearer = math.sqrt(199.9 ** 2 - 60 ** 2)  # 60 cm to the side, and 1 mm nearer to her than before
        self.assertEqual(status(self.corner_turn(lambda t: 200 if t < 2 else nearer, lambda t: 0 if t < 2 else 60))[3], FAIL)
        far_in = dict(radius=lambda t: 300 if t < 2 else 150)
        self.assertEqual(status(self.corner_turn(**far_in))[3], PASS)
        self.assertEqual(status(self.corner_turn(**far_in, aside=lambda t: 0 if t < 2 else 60))[3], FAIL)
        self.assertEqual(status(self.corner_turn(**far_in, cz=lambda t: 150 if t < 2 else 250))[3], FAIL)

    def test_the_lens_never_shows_the_inside_of_her(self):
        self.assertEqual(status(self.corner_turn(lambda t: 30.0, opacity=0.0)), [PASS] * 4)
        self.assertEqual(status(self.corner_turn(lambda t: 30.0, opacity=0.5))[2], FAIL)

    def test_pumping(self):
        stops = [(when + i, name) for i in range(10) for when, name in ((0.5, "key_move"), (1.0, "key_release"))]
        going = dict(events=stops, vx=lambda t: 380 * (0.5 < t % 1))
        calm = make(12, **going, cx=lambda t: -350 - 50 * (t < 10.2), cy=0)
        self.assertEqual(status(rules.pumping(calm, "x")), [PASS] * 3)
        self.assertEqual(status(rules.apply("pumping", make(12, events=stops), {"subject": "x"})), [BLOCKED])
        busy = make(12, **going, cx=lambda t: -350 - 30 * math.sin(2 * math.pi * t), cy=0)
        self.assertEqual(status(rules.pumping(busy, "x")), [FAIL, PASS, PASS])
        wall = make(12, **going, cx=-350, cy=0, names=["Structure:SM_House:A"], lensIn=0)
        self.assertEqual(status(rules.pumping(wall, "x")), [PASS, FAIL, PASS])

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
