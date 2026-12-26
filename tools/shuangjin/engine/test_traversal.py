"""Offline route and trace-contract tests. These never stand in for an Unreal run."""
import math
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools.shuangjin.common.frame import SOURCE, load_city
from tools.shuangjin.engine import traversal as tr
from tools.shuangjin.engine.district_views import _ROOMS


LINE = [(225., 275., 0.), (225.36, 275., 0.)]


def ground(a, b, radius, half=None):
    if half is None:
        return dict(z=radius, overlap=False, mesh="paving")
    return None


class Traversal(unittest.TestCase):
    def test_unreal_profile_arguments_and_native_break_hit_result(self):
        api = Mock()
        ue = SimpleNamespace(SystemLibrary=api, Vector=lambda *xyz: xyz, StaticMeshComponent=Mock,
                             DrawDebugTrace=SimpleNamespace(NONE=0))
        trace = tr.queries(ue, "world")
        a, b = (10, 20, 60), (10, 20, -60)
        api.sphere_trace_single_by_profile.return_value = None
        self.assertIsNone(trace(a, b, 4))
        options = ("MurimGhostCamera", False, [], 0, True)
        api.sphere_trace_single_by_profile.assert_called_once_with("world", a, b, 4, *options)
        actor, component = Mock(), Mock()
        actor.get_actor_label.return_value = "batch"
        component.get_editor_property.return_value.get_name.return_value = "paving"
        result = (True, True, 0., 0., SimpleNamespace(z=43.), SimpleNamespace(to_tuple=lambda: (10, 20, 3)),
                  None, None, None, actor, component)
        api.capsule_trace_single_by_profile.return_value.to_tuple.return_value = result
        hit = trace(a, b, 40, 86)
        self.assertEqual(hit, dict(z=43., overlap=True, actor="batch", mesh="paving", impactCm=[10, 20, 3]))
        api.capsule_trace_single_by_profile.assert_called_once_with("world", a, b, 40, 86, *options)

    def test_real_paths_cover_every_flight_and_keep_the_turns(self):
        city = load_city()
        routes = tr.routes(city)
        segments = {(tuple(a), tuple(b)) for path in routes.values() for a, b in zip(path, path[1:])}
        for flight in city["stairs"] + next(b["flights"] for b in city["crossings"] if b["id"] == "South"):
            self.assertIn((tuple(flight["from"]), tuple(flight["to"])), segments)
        self.assertIn([274, 259, 10], routes["arch-to-hall"])
        self.assertEqual(routes["court-to-tea"][0], routes["court-to-high-street"][0])
        for room, street, inside, opening, yaw in _ROOMS.values():
            self.assertEqual(routes[room][0], street)
            if yaw is None:
                self.assertEqual(routes[room][-1], inside)
            else:
                self.assertAlmostEqual(math.dist(opening, routes[room][-1][:2]), 1.15, delta=.002)
        for path in routes.values():
            points = list(tr.samples(path))
            self.assertTrue(all(0 < math.dist(a[:2], b[:2]) < tr.PITCH + 1e-6 for a, b in zip(points, points[1:])))

    def test_walk_and_return_at_head_height(self):
        sweeps = []

        def trace(a, b, radius, half=None):
            if half is not None:
                self.assertEqual(radius, 40)
                self.assertEqual(a[2] + half, 180)
                sweeps.append((a, b))
            return ground(a, b, radius, half)

        result = tr.check(LINE, trace)
        self.assertEqual(result["faults"], 0)
        self.assertEqual(len(sweeps), 2 * (result["stations"] - 1))
        for out, back in zip(sweeps[::2], sweeps[1::2]):
            self.assertEqual(out, back[::-1])

    def test_step_limit_and_reverse_only_blocker(self):
        def trace(a, b, radius, half=None):
            if half is None:
                return dict(z=radius + (rise if a[0] > 17 else 0), overlap=False, mesh="tread")
            if reverse and a[0] > b[0]:
                return dict(overlap=True, mesh="door")

        rise, reverse = 18., False
        self.assertEqual(tr.check(LINE, trace)["faults"], 0)
        rise = 18.1
        jump = tr.check(LINE, trace)["examples"][0]
        self.assertIn("support jump", jump["reason"])
        self.assertEqual(jump["previous"]["z"], tr.FOOT)
        self.assertEqual(jump["hit"]["z"], tr.FOOT + rise)
        self.assertEqual(jump["deltaCm"], rise)
        rise, reverse = 0., True
        result = tr.check(LINE, trace)
        self.assertEqual(result["examples"][0]["reason"], "blocked back")
        self.assertEqual(result["examples"][0]["hit"]["mesh"], "door")

    def test_no_sweep_across_a_gap_or_initial_overlap(self):
        for obstruction in (None, dict(z=4., overlap=True, mesh="wall")):
            def trace(a, b, radius, half=None):
                if half is None and 5 < a[0] < 31:
                    return obstruction
                return ground(a, b, radius, half)

            result = tr.check(LINE, trace)
            self.assertGreater(result["faults"], 0)
            self.assertEqual(result["sweeps"], 0)

    def test_wide_base_cannot_ride_over_a_rail(self):
        def trace(a, b, radius, half=None):
            if half is None and radius == tr.RADIUS:
                return dict(z=radius + 37., overlap=False, mesh="rail")
            return ground(a, b, radius, half)

        self.assertEqual(tr.check(LINE, trace)["examples"][0]["hit"]["mesh"], "rail")

    def test_bare_ground_is_never_ready(self):
        with self.assertRaisesRegex(RuntimeError, "Unconfirmed collision"):
            list(tr.probe(ground, None, self.fail))

    def test_failed_probe_records_evidence_before_raising_without_pass_marker(self):
        controls = iter(["SM_SouthArch_Deck", "SM_NorthCrossing_Deck", "SM_Stair_ST47", "SM_Pier_Eastquaypier"] * 2)

        def trace(a, b, radius, half=None):
            if half is not None:
                return dict(overlap=False, mesh="wall")
            return dict(z=radius, overlap=False, mesh=next(controls, "paving"))

        logs = []
        with patch.object(tr, "routes", return_value={"test": LINE}), patch.object(tr, "treads", return_value=[]), \
                patch.object(tr, "write_json") as write, self.assertRaisesRegex(RuntimeError, "blocked routes"):
            list(tr.probe(trace, SOURCE / "city.json", logs.append))
        self.assertEqual(write.call_args.args[1]["failed"], ["test"])
        self.assertNotIn("traversal: PASS", logs)

    def test_terrain_at_the_right_grade_cannot_replace_tread_collision(self):
        city = load_city()
        rows = {k: dict(faults=0, examples=[]) for k in tr.routes(city)}

        def bare(a, b, radius):
            return dict(z=a[2] - 50 + radius, overlap=False, mesh="terrain")

        tr.check_treads(city, rows, bare)
        self.assertEqual(rows["arch-to-hall"]["treads"], 34)
        self.assertEqual(rows["ST-47"]["treads"], 56)
        self.assertEqual(rows["east-quay"]["treads"], 14)
        self.assertEqual(rows["haul-steps-dry"]["treads"], 11)
        for row in rows.values():
            self.assertEqual(row["faults"], row.get("treads", 0))


def level(a, b, yaw, half):
    """Open level paving for the load. Footprint queries are the thin ones."""
    return dict(z=2., overlap=False, mesh="paving", actor="") if half == 2. else None


class LoadedWalk(unittest.TestCase):
    """R-04. The proxy, its turns and the choice of routes, without Unreal."""
    CORNER = [(225., 275., 0.), (226., 275., 0.), (226., 276., 0.)]

    @classmethod
    def setUpClass(cls):
        cls.city = load_city()
        cls.loaded = tr.loaded_routes(cls.city)

    def test_every_street_and_every_ordinary_route_is_walked_or_listed_with_a_reason(self):
        left_out = [name for names in tr.UNLOADED.values() for name in names]
        self.assertEqual(len(left_out), len(set(left_out)))
        edges = {frozenset((tuple(a), tuple(b))) for path, _ in self.loaded.values() for a, b in zip(path, path[1:])}
        for street in self.city["streets"]:
            pairs = [frozenset((tuple(a), tuple(b))) for a, b in zip(street["points"], street["points"][1:])]
            covered = all(pair in edges for pair in pairs)
            self.assertNotEqual(covered and street["id"] != "ST-40a", street["id"] in left_out, street["id"])
        for name, path in tr.routes(self.city).items():
            pairs = [frozenset((tuple(a), tuple(b))) for a, b in zip(path, path[1:])]
            self.assertTrue(name in left_out or all(p in edges for p in pairs) or name in (
                "arch-to-hall", "court-to-high-street"), name)  # these two only add the hall veranda and the yard corner

    def test_cart_route_crossings_descent_and_named_stairs_are_loaded(self):
        carts = {s["id"] for s in self.city["streets"] if s["cart"]}
        points = {tuple(p) for p in self.loaded["hoist-to-teahouse"][0]}
        for street in self.city["streets"]:
            if street["id"] in carts:
                self.assertTrue({tuple(p) for p in street["points"]} <= points, street["id"])
        for name in ("south-arch-to-court", "pilgrim-to-beacon", "teahouse-water-stair", "teahouse-stair-lower",
                     "teahouse-stair-upper", "customs-stair", "warehouse-stair"):
            self.assertIn(name, self.loaded)

    def test_interior_flights_match_the_landmark_checks(self):
        from tools.shuangjin.arch.landmarks.check_stairs import TIMBER
        ours = {(tr.FLIGHT_MESH[lot].removeprefix("SM_"), *numbers) for lot, *numbers in tr.FLIGHTS.values()}
        tower = {row for row in TIMBER if row[0].startswith("SignalTower")}
        self.assertEqual(ours, set(TIMBER) - tower)  # every flight is walked under load, or
        self.assertEqual({tuple(numbers) for _, *numbers in tr.TOWER_FLIGHTS.values()}, {row[1:] for row in tower})
        named = {name for names in tr.UNLOADED.values() for name in names}
        self.assertLessEqual(set(tr.TOWER_FLIGHTS), named)  # it is listed with a reason
        for name in ("den-stair", "guildhall-stair", "warehouse-stair", "customs-stair", "teahouse-stair-lower",
                     "teahouse-stair-upper"):
            self.assertIn(name, self.loaded)
        lots = {lot["id"]: lot for lot in self.city["lots"]}
        for name, (lot, *_, low, high, rises, going) in tr.FLIGHTS.items():
            (_, foot, top, _), _ = tr.flight(lots, name, .5, .5)
            self.assertAlmostEqual(math.dist(foot[:2], top[:2]), (rises - 1) * going)
            self.assertAlmostEqual(top[2] - foot[2], high - low)
        half_landing = self.loaded["teahouse-stair-lower"][0]
        self.assertLess(math.dist(half_landing[3], half_landing[4]), 2.5)

    def test_corners_are_turned_in_small_steps_and_the_far_end_turns_round(self):
        for path, turn_round in [(self.CORNER, True), *self.loaded.values()]:
            steps = list(tr.poses(path, turn_round))
            for (a, yaw), (b, turned) in zip(steps, steps[1:]):
                moved, turn = math.dist(a[:2], b[:2]), abs(turned - yaw)
                self.assertTrue(moved < 1e-6 or turn < 1e-6)  # never both at once
                self.assertLessEqual(moved, tr.PITCH + 1e-6)
                self.assertLessEqual(turn, tr.TURN + 1e-6)
        steps = list(tr.poses(self.CORNER, True))
        self.assertAlmostEqual(steps[-1][1] - steps[0][1], 90 + 180)

    def test_clear_walk_goes_out_and_back_with_the_full_load(self):
        boxes = []

        def box(a, b, yaw, half):
            if half != 2.:
                boxes.append((a, b, yaw, half))
                self.assertAlmostEqual(a[2] + half if a[2] <= b[2] else b[2] + half, tr.LOAD["heightCm"], delta=.2)
            return level(a, b, yaw, half)

        result = tr.check_load(self.CORNER, ground, box, True)
        self.assertEqual((result["faults"], result["turnPoses"]), (0, 270))
        self.assertEqual(result["sweeps"], 2 * (result["stations"] - 1))
        self.assertEqual(len(boxes), result["sweeps"])
        for out, back in zip(boxes[::2], boxes[1::2]):
            self.assertEqual(out[:2], back[1::-1])

    def test_a_corner_too_tight_for_the_load_is_caught_only_while_turning(self):
        def box(a, b, yaw, half):
            if half != 2. and 20 < yaw < 70:
                return dict(z=0., overlap=True, mesh="wall", actor="")
            return level(a, b, yaw, half)

        result = tr.check_load(self.CORNER, ground, box)
        self.assertEqual(set(result["kinds"]), {"load blocked turning: wall"})

    def test_a_short_going_is_climbed_level_then_down_and_a_real_block_is_still_caught(self):
        def height(x):  # 18 cm rises on 26 cm goings, falling to the east, as on ST-47
            return -18. * math.floor(x / 26.)

        def foot(a, b, radius, half=None):
            return dict(z=height(a[0]) + radius, overlap=False, mesh="stair", actor="")

        def stair(post):
            def box(a, b, yaw, half):
                low, high = min(a[0], b[0]) - 25, max(a[0], b[0]) + 25
                if half == 2.:
                    return dict(z=height(low) + 2., overlap=False, mesh="stair", actor="")
                for i in range(41):  # the underside against the tread below its rear edge
                    x, z = (a[k] + (b[k] - a[k]) * i / 40 for k in (0, 2))
                    if z - half < height(x - 25) - .01 or post and low < 130 < high:
                        return dict(z=z, overlap=False, mesh="post" if post else "stair", actor="")
                return None
            return tr.check_load([(225., 275., 0.), (228., 275., -1.98)], foot, box)

        self.assertEqual(stair(False)["faults"], 0)
        self.assertIn("load blocked out: post", stair(True)["kinds"])

    def test_a_carrier_leaves_the_drawn_line_only_at_listed_points(self):
        self.assertLessEqual(set(tr.CARRIED), set(self.loaded))
        for name, (path, _) in self.loaded.items():
            line, drawn = tr.carried(name, path), {tuple(p[:2]) for p in path}
            self.assertLessEqual(set(tr.CARRIED.get(name, {})), drawn, name)
            if name not in tr.CARRIED:
                self.assertEqual(line, list(path))
            for p in line:  # stays inside the drawn way
                gap = min(math.dist(p[:2], [a + (b - a) * i / 40 for a, b in zip(u[:2], v[:2])])
                          for u, v in zip(path, path[1:]) for i in range(41))
                self.assertLess(gap, 1.9, (name, p))

    def test_a_block_on_a_level_way_stops_the_load_whatever_mesh_it_belongs_to(self):
        def over(mesh, height, stairs=()):
            def box(a, b, yaw, half):
                return dict(z=2. + height, overlap=False, mesh=mesh, actor="") if half == 2. else None
            return tr.check_load(LINE, ground, box, True, stairs)

        self.assertEqual(over("kerb", 18.)["faults"], 0)
        self.assertIn("obstacle under the load: rail", over("rail", 30.)["kinds"])
        self.assertIn("obstacle under the load: paving", over("paving", 50.)["kinds"])  # it also carries the feet
        away = [("paving", (5000., 0., 0.), (5300., 0., 180.), 30., 10, 200., False)]
        self.assertIn("obstacle under the load: paving", over("paving", 50., away)["kinds"])  # a stair elsewhere in it

    def test_only_the_treads_of_a_listed_stair_may_lie_higher_under_the_load(self):
        """Ten steps of 18 on 28 cm. The load stops halfway up and turns round over the treads."""
        def height(x):
            return 18. * min(10, max(0, math.floor(x / 28.) + 1))

        def foot(a, b, radius, half=None):
            return dict(z=height(a[0]) + radius, overlap=False, mesh="stair", actor="")

        def climb(stairs, block=0., turn_round=True):
            def box(a, b, yaw, half):
                if half != 2.:
                    return None
                a_ = math.radians(yaw)
                reach = 25. * abs(math.cos(a_)) + 60. * abs(math.sin(a_))
                return dict(z=height(a[0] + reach) + block * (100 < a[0] < 130) + 2., overlap=False, mesh="stair", actor="")
            return tr.check_load([(224.5, 275., 0.), (226.4, 275., .9)], foot, box, turn_round, stairs)

        listed = [("stair", (0., 0., 0.), (280., 0., 180.), 28., 10, 200., False)]
        whole = climb(listed)
        self.assertEqual(whole["faults"], 0, whole["kinds"])
        self.assertGreater(whole["maxLiftCm"], 30)  # two treads or more as it swings
        self.assertEqual(whole["overTreadsCm"], {"stair": whole["maxLiftCm"]})  # and the report names them
        self.assertIn("obstacle under the load: stair", climb([])["kinds"])
        self.assertIn("obstacle under the load: stair", climb(listed, block=40., turn_round=False)["kinds"])

    def test_the_ramp_formula_is_the_hull_that_the_timber_stair_builds(self):
        from tools.shuangjin.arch import joinery
        from tools.shuangjin.common.meshkit import Mesh
        for name, (*_, low, high, rises, going) in tr.FLIGHTS.items():
            mesh, climb = Mesh(name), high - low
            run = joinery.stair(mesh, 0, 0, 0, climb, w=2., going=going, rise=climb / rises)
            self.assertAlmostEqual(run, (rises - 1) * going)
            profile = {(round(y, 6), round(z, 6)) for _, y, z in mesh.hulls[0]}
            for d in [run * i / 60 for i in range(61)] + [run + .1]:
                top = max(z0 + (z1 - z0) * (d - y0) / (y1 - y0) for y0, z0 in profile for y1, z1 in profile
                          if y0 <= d <= y1 and y0 < y1)
                self.assertAlmostEqual(tr.ramp_height(d * 100, run * 100, climb * 100), top * 100, 3, (name, d))

    def test_a_short_timber_flight_is_climbed_on_its_ramp_but_a_lip_or_a_block_on_it_is_caught(self):
        """The lower customs flight: seven rises, where the ramp stands 7 cm above the treads under the load."""
        listed = next(s for s in tr.load_stairs(self.city) if s[0] == "SM_CustomsHouse_Interior" and s[4] == 7)
        lots = {lot["id"]: lot for lot in self.city["lots"]}
        path, _ = tr.flight(lots, "customs-lower", .7, .5)
        foot, head = listed[1:3]
        run, climb = math.dist(foot[:2], head[:2]), head[2] - foot[2]
        ux, uy = (head[0] - foot[0]) / run, (head[1] - foot[1]) / run

        def height(x, y, ahead=0.):
            d = (x - foot[0]) * ux + (y - foot[1]) * uy + ahead
            return foot[2] + (min(climb, (d + 5) * climb / (run + 5)) if d > -5 else 0.), d

        def feet(a, b, radius, half=None):
            return dict(z=height(*a[:2])[0] + radius, overlap=False, mesh="SM_CustomsHouse_Interior", actor="")

        def climb_with(extra, start, end):
            def box(a, b, yaw, half):
                if half != 2.:
                    return None
                top, d = height(*a[:2], 25.)
                return dict(z=top + extra * (start < d < end) + 2., overlap=False, mesh="SM_CustomsHouse_Interior", actor="")
            return tr.check_load(path, feet, box, False, [listed])

        clear = climb_with(0., 0, 0)
        self.assertEqual(clear["faults"], 0, clear["examples"][:1])
        self.assertGreater(clear["maxLiftCm"], tr.STEP)  # so the listed ramp is what lets it pass
        for extra in (5., 50.):
            with self.subTest(extra=extra):
                self.assertIn("obstacle under the load: SM_CustomsHouse_Interior", climb_with(extra, 40, 60)["kinds"])

    def test_listed_stairs_have_their_own_mesh_and_an_even_legal_rise(self):
        from tools.shuangjin.engine import tables
        stairs, known = tr.load_stairs(self.city), tables.manifest_rows()
        self.assertGreater(len(stairs), 60)
        self.assertEqual(sum(ramp for *_, ramp in stairs), len(tr.FLIGHTS))
        for mesh, foot, head, going, rises, width, ramp in stairs:
            self.assertIn(mesh, known)
            self.assertLessEqual((head[2] - foot[2]) / rises, tr.STEP + .01, mesh)
            self.assertGreater((head[2] - foot[2]) / rises, 5, mesh)
            self.assertGreater(going, 20 if mesh.startswith("SM_House") else 24.9, mesh)
        houses = {mesh for mesh, *_ in stairs if mesh.startswith("SM_House")}
        self.assertEqual(houses, {f"SM_House_{lot}" for lot in ("D2_12", "D3_21", "D4_24", "D5_05", "D6_08")})

    def test_missing_footing_or_a_load_inside_a_wall_never_passes(self):
        gap = tr.check_load(LINE, lambda *a: None, level)
        self.assertEqual(set(gap["kinds"]), {"no footing: nothing", "no clear stretch: nothing"})
        inside = tr.check_load(LINE, ground, lambda *a: dict(z=0., overlap=True, mesh="wall", actor=""))
        self.assertIn("load has no room to stand: wall", inside["kinds"])

    def run_probe(self, door, blocked=False):
        controls = iter([*tr.CONTROLS] * 2)

        def trace(a, b, radius, half=None):
            return dict(z=radius, overlap=False, mesh=next(controls, "paving"), actor="")

        seen = []

        def box(a, b, yaw, half):
            if half == 115.:
                seen.append(yaw)
                return door
            if blocked and half != 2.:
                return dict(z=0., overlap=False, mesh="beam", actor="")
            return level(a, b, yaw, half)

        logs = []
        with patch.object(tr, "loaded_routes", return_value={"test": (LINE, False)}), \
                patch.object(tr, "write_json") as write:
            try:
                list(tr.loaded_probe(trace, box, SOURCE / "city.json", logs.append))
            finally:
                self.report = write.call_args.args[1] if write.called else None
        return logs

    def test_report_names_the_proxy_and_a_failure_raises_after_it_is_written(self):
        shut = dict(z=100., overlap=False, mesh="SM_Door_Lattice_80", actor="door")
        self.assertEqual(self.run_probe(shut)[-1], "loaded: PASS")
        self.assertEqual(self.report["load"], tr.LOAD)
        self.assertIn("No project document", self.report["loadSource"])
        self.assertEqual(sum(map(len, self.report["notLoaded"].values())), sum(map(len, tr.UNLOADED.values())))
        with self.assertRaisesRegex(RuntimeError, "Blocked under load"):
            self.run_probe(shut, blocked=True)
        self.assertEqual(self.report["failed"], ["test"])

    def test_a_load_that_passes_a_shut_door_voids_the_run(self):
        for door in (None, dict(z=0., overlap=False, mesh="SM_House_D4_24", actor="")):
            with self.assertRaisesRegex(RuntimeError, "did not stop the load"):
                self.run_probe(door)
            self.assertIsNone(self.report)

    def test_box_query_uses_the_load_size_and_the_same_profile(self):
        api = Mock()
        api.box_trace_single_by_profile.return_value = None
        ue = SimpleNamespace(SystemLibrary=api, Vector=lambda *xyz: xyz, Rotator=lambda **k: k["yaw"],
                             DrawDebugTrace=SimpleNamespace(NONE=0))
        self.assertIsNone(tr.box_query(ue, "world")((1, 2, 3), (4, 5, 6), 30., 118.))
        api.box_trace_single_by_profile.assert_called_once_with(
            "world", (1, 2, 3), (4, 5, 6), (25., 60., 118.), 30., "MurimGhostCamera", False, [], 0, True)


if __name__ == "__main__":
    unittest.main()
