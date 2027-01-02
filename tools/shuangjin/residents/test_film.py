"""Check the plan, the sole measurement and the sheets of film.py without starting the game."""

import json
import math
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None

from tools.shuangjin.residents import film

ROOT = Path(__file__).resolve().parents[3]
PERSON = dict(id=1, key="Porter", tall=178.)
WORK = dict(frames=90, loop=True, kind="Once")
SIT = dict(frames=54, loop=False, kind="Once", top=dict(x=.02, y=.44, z=.47, half=[.18, .18]))
SLEEP = dict(frames=150, loop=True, kind="Once", top=dict(x=-.07, y=.78, z=.475, half=[1., .47]))
GAIT = dict(frames=36, loop=True, kind="Gait", cycleCm=66., plant={"l": [[0., .64]], "r": [[.5, 1.14]]})


def arguments(*words):
    return film.options(list(words))


def make(move, facts, *words):
    args = arguments(*words)
    return film.take(PERSON, move, facts, args.sides, args, 1.2)


class Plan(unittest.TestCase):
    def test_every_camera_looks_at_the_person_from_the_asked_distance(self):
        for facts, spot, far in ((WORK, "open", 300.), (SIT, "stool", 300.), (SLEEP, "bed", film.SPOTS["bed"]["far"])):
            one = make("Any", facts, "--far", "300")
            self.assertEqual(one["spot"], spot)
            self.assertEqual([p["side"] for p in one["parts"]], ["front", "side", "back"])
            for part in one["parts"]:
                x, y, _, yaw, _ = part["camera"]
                middle = film.SPOTS["bed"]["at"] if spot == "bed" else part["start"]
                gap = middle[0] - x, middle[1] - y
                self.assertAlmostEqual(math.hypot(*gap), far, places=3)
                self.assertAlmostEqual(math.remainder(math.degrees(math.atan2(gap[1], gap[0])) - yaw, 360), 0., places=6)

    def test_a_sitter_starts_in_front_of_the_middle_of_the_seat(self):
        one = make("SitDown", SIT)
        spot, start = film.SPOTS["stool"], one["parts"][0]["start"]
        back = film.ahead(spot["yaw"], -44., -2.)      # behind the person, and to their left
        self.assertAlmostEqual(start[0] + back[0], spot["at"][0])
        self.assertAlmostEqual(start[1] + back[1], spot["at"][1])
        self.assertEqual(start[2], spot["at"][2])

    def test_a_gait_also_walks_past_a_fixed_camera(self):
        one = make("Loaded", GAIT)
        last = one["parts"][-1]
        self.assertEqual((last["side"], last["follow"]), ("pass", False))
        self.assertTrue(all(part["follow"] for part in one["parts"][:-1]))
        self.assertAlmostEqual(one["speed"] * GAIT["frames"], GAIT["cycleCm"])
        self.assertAlmostEqual(one["speed"] * last["length"], film.PASS_CM, delta=one["speed"])

    def test_pictures_are_spread_over_the_whole_clip(self):
        self.assertEqual(film.shots_of(90, 4), [0, 30, 60, 90])
        self.assertEqual(film.shots_of(2, 8), [0, 1, 2])

    def test_no_session_outlasts_the_forced_weather(self):
        takes = [make("Loaded", GAIT) for _ in range(20)]
        parts = film.segments(takes)
        self.assertEqual(sum(map(len, parts)), 20)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(sum(map(film.cost, some)) <= film.SEGMENT for some in parts))

    def test_the_hook_waits_long_enough_and_signals_with_a_picture(self):
        from tools.shuangjin.engine import capture as city
        takes = [make("Loaded", GAIT)]
        steps = film.script(0, takes, city)["steps"]
        ops = [s["op"] for s in steps]
        shot = ops.index("capture_screenshot")
        self.assertEqual(ops[shot + 1:], ["wait_frames", "quit_app"])
        self.assertGreater(steps[shot + 1]["frames"], film.cost(takes[0]))

    def test_the_seat_and_the_bed_stand_in_the_city(self):
        for name in ("stool", "bed"):
            spot, found = film.SPOTS[name], []
            for path in (ROOT / "Staging/Crossings/Placements").glob("*dressing*.json"):
                found += [r for r in rows_of(path) if r.get("mesh") == spot["piece"] and math.dist(r["at"], spot["at"]) < .2]
            self.assertEqual(len(found), 1, name)
            across = math.remainder(found[0]["yaw"] - spot["yaw"], 90.)
            self.assertAlmostEqual(across, 0., delta=.1, msg=name)

    def test_wrong_distances_are_refused(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            arguments("--far", "900")


def rows_of(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else [r for v in data.values() if isinstance(v, list) for r in v if isinstance(r, dict)]


@unittest.skipIf(np is None, "needs NumPy and Pillow")
class Soles(unittest.TestCase):
    def test_a_foot_that_stays_put_does_not_slide(self):
        path = np.tile((5., 5., 0.), (20, 1))
        path[8:12, 2] = 6.                              # a step to another place
        path[12:, 0] = 40.
        self.assertEqual(film.slides(path, 0.)["mm"], 0.)

    def test_a_drift_under_load_is_measured(self):
        path = np.zeros((20, 3))
        path[:, 0] = .05 * np.arange(20)
        found = film.slides(path, 0.)
        self.assertAlmostEqual(found["mm"], 9.5, places=6)
        path[[0, -1], 2] = 3.                           # it lands and leaves, and neither of those frames counts
        self.assertAlmostEqual(film.slides(path, 0.)["mm"], 7.5, places=6)
        path[:, 2] = 3.
        self.assertEqual(film.slides(path, 0.)["mm"], 0.)

    def test_only_a_foot_that_the_game_keeps_still_can_slide(self):
        path = np.zeros((20, 3))
        path[:, 0] = .05 * np.arange(20)
        self.assertEqual(film.slides(path, 0., [False] * 20)["mm"], 0.)
        self.assertEqual(film.slides(path, np.full(20, -1.), [True] * 20)["mm"], 0.)      # above its own floor
        self.assertGreater(film.slides(path, 0., [True] * 20)["mm"], 9.)

    def test_the_games_word_about_its_feet_is_read_from_the_log(self):
        line = "LogMurimGame: Display: 01_Porter Sit {} {} at X=-1.500 Y=2.000 Z=400.250 yaw 3.0 lift 0.00 pitch 0.0"
        told = film.feet_told(["[FILM] feet 0 1 7", line.format("left", "stands"), "noise", line.format("right", "swings"),
                               line.format("left", "swings")])
        self.assertEqual(told, {"0 1 7": {"l": [True, 400.25], "r": [False, 400.25]}})

    def test_soles_of_somebody_out_of_view_prove_nothing(self):
        row = dict(seen=True, eyeOffCm=0.)
        self.assertTrue(film.filmed([row, row]))
        self.assertFalse(film.filmed([row, dict(row, seen=False)]))
        self.assertFalse(film.filmed([row, dict(row, eyeOffCm=300.)]))

    def test_a_refused_order_counts_unless_it_may_be_refused(self):
        no = "LogMurimGame: Warning: Move refused. Use murim.Residents.Do <id> ..."
        lines = ["[FILM] order murim.Residents.Do 1 Sit", "[FILM] order ?murim.Residents.Do 1 PutOn", no]
        self.assertEqual(film.refusals(lines), [])
        self.assertEqual(film.refusals([*lines, "[FILM] order murim.Residents.Do 1 Work", no]), ["murim.Residents.Do 1 Work"])

    def test_a_standing_foot_that_sinks_is_told(self):
        path = np.zeros((6, 3))
        path[2:4, 2] = -1.2
        points = {side: dict(heel=("foot", None), ball=("ball", None)) for side in "lr"}
        one = dict(floor=0., live=True, parts=[dict(side="front")])
        ground = {f"{s} {n}": 0. for s in "lr" for n in ("heel", "ball")}
        rows = [dict(frame=k, seen=True, eyeOffCm=0., ground=ground) for k in range(6)]
        with mock.patch.object(film, "soles", lambda *_: {f"{s} {n}": path for s in "lr" for n in ("heel", "ball")}):
            for stands, sunk in ((True, 1.2), (False, 0.)):
                told = {f"0 0 {k}": dict(l=[stands, 0.], r=[stands, 0.]) for k in range(6)}
                self.assertEqual(film.judge(one, 0, dict(parts=[rows]), points, told)[0]["sunkCm"], sunk)
            slope = [dict(row, ground=dict.fromkeys(ground, -1.2 if 2 <= k < 4 else 0.)) for k, row in enumerate(rows)]
            told = {f"0 0 {k}": dict(l=[True, 0.], r=[True, 0.]) for k in range(6)}
            self.assertEqual(film.judge(one, 0, dict(parts=[slope]), points, told)[0]["sunkCm"], 0.)      # the floor goes down as well
        with mock.patch.object(film, "soles", lambda *_: {f"{s} {n}": path for s in "lr" for n in ("heel", "ball")}):
            self.assertEqual(film.judge({**one, "live": False}, 0, dict(parts=[slope]), points, {})[0]["sunkCm"], 1.2)

    def test_stretches(self):
        self.assertEqual(film.stretches([True, True, False, True]), [(0, 1), (3, 3)])
        self.assertEqual(film.stretches([False, False]), [])

    def test_a_sheet_stays_within_2000_pixels(self):
        one = make("Loaded", GAIT, "--frames", "12")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(film, "RAW", Path(tmp)):
            for n, part in enumerate(one["parts"]):
                for frame in part["shots"][:-1]:          # the last one is lost and shows as missing
                    Image.new("RGB", film.SIZE, (90, 120, 90)).save(film.picture(0, n, frame))
            film.sheet(0, one, Path(tmp) / "a.jpg")
            with Image.open(Path(tmp) / "a.jpg") as image:
                self.assertLessEqual(max(image.size), 2000)


class Game(unittest.TestCase):
    """The generator that runs in the game, with a stand-in for the player."""

    def film(self, one):
        calls = []

        class Player:
            def __init__(self):
                spot = types.SimpleNamespace(to_tuple=lambda: (1., 2., 3.))
                actor = types.SimpleNamespace(get_actor_location=lambda: spot, get_actor_rotation=lambda: types.SimpleNamespace(yaw=7.))
                part = types.SimpleNamespace(**{n: lambda *_: None for n in ("set_bounds_scale", "play_animation", "set_play_rate", "set_position")})
                self.people = {one["mesh"]: (actor, part)}

            def __getattr__(self, name):
                return lambda *a: calls.append((name, a)) or dict(frame=a[-1], joints={}) if name != "people" else None

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(film, "ue", types.SimpleNamespace(load_asset=lambda _: object(), log=lambda _: None)):
            frames = sum(1 for _ in film.act(Player(), one, 0, Path(tmp)))
            raw = json.loads((Path(tmp) / "000.json").read_text(encoding="utf-8"))
        return frames, raw, calls

    def test_it_takes_the_planned_frames_and_brings_the_person_home(self):
        one = make("Loaded", GAIT)
        frames, raw, calls = self.film(one)
        self.assertLessEqual(frames, film.cost(one))
        self.assertEqual([len(p) for p in raw["parts"]], [p["length"] + 1 for p in one["parts"]])
        self.assertEqual(sum(name == "shoot" for name, _ in calls), sum(len(p["shots"]) for p in one["parts"]))
        self.assertEqual([a for name, a in calls if name == "put"][-1][1:], ((1., 2., 3.), 7.))

    def test_live_only_the_games_own_orders_move_the_person(self):
        args = arguments("--live", "--to", "Somewhere")
        for name in film.LIVE:
            one = film.live_take({**PERSON, "moves": dict(Sit=SIT, Sleep=SLEEP)}, name, args)
            frames, raw, calls = self.film(one)
            self.assertLessEqual(frames, film.cost(one))
            self.assertEqual(sum(call == "put" for call, _ in calls), len(one["parts"]) + 1)
            given = [a[0] for call, a in calls if call == "run" and "Feet" not in a[0]]
            self.assertEqual(len(given), 3 * len(one["parts"][0]["orders"] + one["parts"][0]["last"]))
            self.assertFalse(any(order.startswith("?") for order in given))
            self.assertTrue(all(when < film.LIVE[name]["length"] for when, _ in film.LIVE[name]["orders"]))

    def test_at_the_door_the_pictures_begin_with_the_walk_and_end_before_the_take(self):
        moves = dict(TakeOff=dict(frames=80), Loaded=dict(carry={"ik_hand_gun": "Bundle"}))
        for name, wait in (("Door", 0), ("DoorBundle", 80)):
            one = film.live_take({**PERSON, "moves": moves}, name, arguments("--live", "--to", "Elsewhere"))
            self.assertEqual(one["spot"], "door")
            for part in one["parts"]:
                walk = film.LIVE[name]["walk"] + wait
                self.assertIn((walk, f"murim.Residents.Walk 1 {film.SPOTS['door']['goal']}"), part["orders"])
                self.assertEqual(part["shots"][0], walk)
                self.assertLess(part["shots"][-1], part["length"])
                self.assertFalse(part["follow"])

    def test_only_those_who_walk_with_the_bundle_carry_it_to_the_door(self):
        self.assertTrue(film.takes_part(dict(moves=dict(Loaded=dict(carry={"ik_hand_gun": "Bundle"}))), "DoorBundle"))
        self.assertFalse(film.takes_part(dict(moves=dict(Loaded=dict())), "DoorBundle"))
        self.assertTrue(film.takes_part(dict(moves={}), "Door"))


if __name__ == "__main__":
    unittest.main()
