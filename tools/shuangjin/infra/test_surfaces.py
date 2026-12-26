"""Geometry regressions that do not require Blender or a local mesh cache."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import bridges, kit, stair_check, streets, walls


class SurfaceTests(unittest.TestCase):
    def test_study_risers_fail_at_the_mesh_builder(self):
        city = frame.load_city()
        south = next(b for b in city["crossings"] if b["id"] == "South")
        deck = bridges.south_treads(city)
        self.assertEqual(len(deck), 39)
        self.assertTrue(np.allclose(deck[24], [-4, 4, 8], atol=.001))
        south["flights"][0]["risers"] = 10
        with self.assertRaisesRegex(ValueError, "construction limit"):
            bridges.south_treads(city)

    def test_shared_flights_need_the_same_endpoints_and_risers(self):
        a = {"id": "A1", "street": "A", "width": 3., "from": [0, 0, 0], "to": [2, 0, 1], "risers": 6}
        b = dict(a, id="B1", street="B", width=4.)
        c = dict(a, id="C1", street="C", to=[2.1, 0, 1])
        self.assertEqual(streets.stair_groups({"stairs": [a, b, c]}), {"B": [b], "C": [c]})
        with self.assertRaisesRegex(ValueError, "Shared stair"):
            streets.stair_groups({"stairs": [a, dict(b, risers=7)]})

    def test_beacon_landing_cheek_carries_the_cross_lane(self):
        city = frame.load_city()
        city["stairs"] = [f for f in city["stairs"] if f["street"] == "ST-05d"]
        with patch.object(streets, "save") as save:
            streets.stairs(city, streets.ground.load(), streets.Shelter(city), [], [])
        vertices = np.vstack(save.call_args.args[2].v)
        flight = city["stairs"][-1]
        a, b = np.asarray([flight["from"], flight["to"]])
        _, side, z = kit.Axis(*a[:2], *(b - a)[:2]).local(vertices).T
        p, q = np.asarray(next(s["points"][:2] for s in city["streets"] if s["id"] == "ST-39"))
        along, across, _ = kit.Axis(*p[:2], *(q - p)[:2]).local(vertices).T
        # The cheek must still retain the cut, with a cap that can be stepped onto from both sides.
        crossing = (abs(across) < .4) & (side > flight["width"] / 2 + .02)
        grade = p[2] + along * (q[2] - p[2]) / np.linalg.norm((q - p)[:2])
        self.assertLess(z[crossing].min(), a[2])
        self.assertLessEqual(abs(z[crossing].max() - b[2]), bridges.MAX_RISE)
        self.assertLessEqual(abs((z - grade)[crossing].max()), bridges.MAX_RISE)

    def test_slab_variation_can_make_only_one_side_too_high(self):
        rows = [(0, .3, .18), (.3, .6, .36)]
        v = np.array([[.15, -.6, .18], [.15, .6, .18], [.45, -.6, .36], [.45, .6, .36]])
        self.assertAlmostEqual(stair_check.check_steps("A", v, rows, 2., 0.), .18)
        v[-1, 2] += .002
        with self.assertRaisesRegex(ValueError, "measured rise"):
            stair_check.check_steps("A", v, rows, 2., 0.)
        with self.assertRaisesRegex(ValueError, "tread 2"):
            stair_check.check_steps("A", v[:-1], rows, 2., 0.)

    def test_cut_cannot_hide_a_tread_or_leave_a_corner_unsupported(self):
        ax = kit.Axis(225, 275, 1, 0)
        rows = [(0, .3, .18)]
        v = np.array([[x, y, -.5] for x in (0, .3) for y in (-1, 1)])
        with patch.object(stair_check.ground, "subgrade", return_value=np.full((1, 9), -.25)):
            stair_check.check_terrain("A", ax, rows, 2., v)
            v[-1, 2] = -.2
            with self.assertRaisesRegex(ValueError, "footing"):
                stair_check.check_terrain("A", ax, rows, 2., v)
        with patch.object(stair_check.ground, "subgrade", return_value=np.full((1, 9), .2)):
            with self.assertRaisesRegex(ValueError, "covers"):
                stair_check.check_terrain("A", ax, rows, 2.)

    def test_convex_steps_must_have_one_level_full_width_body_per_tread(self):
        m = kit.Mesh("two treads")
        ax = kit.Axis(324., 79., 3., -2.)
        rows = [(0., .26, 1.178), (.26, .52, 1.356)]
        for a, b, h in rows:
            streets.tread_hull(m, ax, a, b - a, 3., .4, h)
        check = stair_check.check_hulls
        self.assertAlmostEqual(check("A", ax, m.hulls, rows, 3., 1.), .178)
        with self.assertRaisesRegex(ValueError, "tread 2"):
            check("A", ax, m.hulls[:1], rows, 3., 1.)
        with self.assertRaisesRegex(ValueError, "tread 1"):
            check("A", ax, m.hulls + m.hulls[:1], rows, 3., 1.)
        m.hulls[1][-1, 2] -= .002
        with self.assertRaisesRegex(ValueError, "tread 2"):
            check("A", ax, m.hulls, rows, 3., 1.)

    def test_correctly_shaped_collision_boxes_cannot_exceed_the_rise_limit(self):
        m = kit.Mesh("high step")
        ax = kit.Axis(225, 275, 1, 0)
        streets.tread_hull(m, ax, 0., .26, 3., .4, 1.181)
        with self.assertRaisesRegex(ValueError, "collision rise"):
            stair_check.check_hulls("A", ax, m.hulls, [(0., .26, 1.181)], 3., 1.)

    def test_first_tread_meets_the_entry_stones(self):
        m = kit.Mesh("entry")
        ax = kit.Axis(267.115, 68.967, 2.827, .55)
        streets.threshold(m, ax, 3., 14.097, 13.50, "Stone_Step")
        streets.tread_hull(m, ax, 0., .32, 3., 13.50, 14.097 + 1.6 / 9)
        entry, first = [ax.local(h) for h in m.hulls]
        self.assertAlmostEqual(entry[:, 2].max(), np.vstack(m.v)[:, 2].max())
        self.assertAlmostEqual(entry[:, 0].max(), first[:, 0].min())
        self.assertGreaterEqual(-entry[:, 0].min(), .20)
        self.assertLess(first[:, 2].max() - entry[:, 2].max(), .18)

    def test_lining_and_collision_leave_the_entire_water_view_clear(self):
        m = kit.Mesh("screen")
        ax = kit.Axis(277.35, 267.2, 0, -1)
        x0, x1, sill, head = .75, 1.75, 10.76, 11.39
        walls.water_window(m, ax, 5.9, 10., 10.64, 13.56, 13.9, .34, (x0, x1, sill, head),
                           np.random.default_rng(261), 821, .26)
        self.assertEqual(len(m.hulls), 4)
        for part in [*m.v, *m.hulls]:
            x, _, z = ax.local(part).T
            self.assertTrue(x.max() <= x0 + 1e-6 or x.min() >= x1 - 1e-6 or
                            z.max() <= sill + 1e-6 or z.min() >= head - 1e-6)

    def test_drying_tiles_stay_on_boards_with_one_shelf_clear(self):
        ax, rng = kit.Axis(225, 275, 1, 0), np.random.default_rng(309)
        length = np.hypot(15.33, 23) / 7 - .4
        empty = []
        for bay in range(7):
            m = kit.Mesh("rack")
            with patch.object(m, "box", wraps=m.box) as boxes:
                walls.drying_shelf(m, ax, bay, 0., length, 0., rng)
            v = np.vstack(m.v)
            self.assertFalse(m.hulls)
            self.assertTrue((v.min(0) >= [-1e-6, .06999, -.10001]).all())
            self.assertTrue((v.max(0) <= [length + 1e-6, .49001, .871]).all())
            tiles = [(pos, size[2]) for (pos, size, mat, *_), _ in boxes.call_args_list if mat == "Tile_Roof"]
            for level in (0, 1):
                row = [(pos, h) for pos, h in tiles if int(pos[2] > .4) == level]
                if not row:
                    empty.append((bay, level))
                for pos, h in row:
                    bottom = pos[2] - h / 2
                    touches = any(abs(p[2] + k / 2 - bottom) < 1e-6 and np.linalg.norm(pos[:2] - p[:2]) < .015
                                  for p, k in row)
                    self.assertTrue(touches or abs(bottom - level * .62 - .0175) < 1e-6)
        self.assertEqual(empty, [(2, 1)])

    def test_rebedding_changes_only_open_undersides_in_the_repair_area(self):
        m = kit.Mesh("outer edge")
        angle = np.arange(12) * np.pi / 6
        rim = np.column_stack([.1 * np.cos(angle), .2 * np.sin(angle), np.zeros(12)])
        stones = [kit.P(e, 136.26, 11.36) + rim for e in (245.33, 245.85)]
        kit.st.blocks(m, stones, depth=.1, mat="Stone_Step")
        old = m.v[0].copy()
        with patch.object(streets.ground, "subgrade", side_effect=lambda e, s: np.full_like(e, 11.15)):
            streets.bed_exposed_paving(m, {}, 4, 2)
        self.assertTrue((m.v[0][:12, 2] < 11.15).all())
        np.testing.assert_array_equal(old[:, :2], m.v[0][:, :2])
        np.testing.assert_array_equal(old[12:], m.v[0][12:])

    def test_grit_stays_below_the_low_side_of_a_grade_break(self):
        m = kit.Mesh("landing")
        m.box([.5, .5, .45], [1., 1., .1], "Stone_Paver")
        before = m.v[0].copy()
        grit = np.array([[0., 0., .58], [1., 0., .58], [1., 1., .58], [0., 1., .58]])
        streets.fit_bedding(m, grit, np.array([[0, 1, 2], [0, 2, 3]]), 1.)
        self.assertTrue((grit[:, 2] < .5).all())
        np.testing.assert_array_equal(m.v[0], before)


if __name__ == "__main__":
    unittest.main()
