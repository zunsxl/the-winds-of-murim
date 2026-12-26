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


if __name__ == "__main__":
    unittest.main()
