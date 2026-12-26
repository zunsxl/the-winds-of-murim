"""Synthetic footing regressions. No staged files or Unreal needed."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import cache_data
from tools.shuangjin.common.frame import CENTRE
from tools.shuangjin.dressing import footing, library, streets, verify_streets
from tools.shuangjin.dressing.compose import Item


class FootingTests(unittest.TestCase):
    def test_contact_samples_keep_signed_coordinates_and_order(self):
        triangles = np.array([[[.01, -.01, .01], [0., -.01, .01], [0., -.02, 0.]],
                              [[0., -.02, 0.], [0., -.01, .01], [-.01, -.01, .01]]])
        step = .022
        with patch.object(library, "_tris", return_value=triangles):
            samples = library.samples("small-contact-test", step)
        grid = np.round(triangles.reshape(-1, 3) / (step * .6)).astype(np.int32)
        np.testing.assert_array_equal(samples, np.unique(grid, axis=0) * (step * .6))

    def test_actual_slope_joint_and_miss(self):
        # Z rises to the east and falls to the south. The paver covers only one corner.
        tri = np.array([[[0., 0., 0.], [1., 0., .1], [0., 1., .2]],
                        [[0., 0., .3], [.2, 0., .3], [0., .2, .3]]])
        contact = footing.Surface([tri]).top(CENTRE + np.array([[.2, -.3], [.05, -.05], [.9, -.9]]))
        np.testing.assert_allclose(contact, [.08, .3, -np.inf])

    def test_meshkit_quad_and_triangle(self):
        v = np.eye(5, 3)
        indices = np.array([0, 1, 2, ~3, 1, 3, ~4])
        with patch.object(footing, "geometry", return_value=(v, indices)):
            np.testing.assert_equal(footing.triangles(None), v[[[0, 1, 2], [0, 2, 3], [1, 3, 4]]])

    def test_rigid_stack_and_independent_bearings(self):
        table = Item("test", 0., 0., 0., 90.)
        cup = Item("cup", 0., 1., .6, 120., base=0, kind="on")
        v = np.array([[1., 1., 0.], [1., -1., 0.], [-1., -1., 0.], [-1., 1., 0.]])
        grade = .03 * v[:, 0] - .02 * v[:, 1]
        with patch.object(footing, "soles", return_value=(v, np.arange(4))):
            err, pitch, roll = footing.fit(table, grade)
            self.assertLess(err, .0001)
            footing.place([table, cup], 0, .5, pitch, roll)
            np.testing.assert_allclose(footing.rotation(table).apply(v)[:, 2], grade, atol=.0001)
            difference = [cup.e - table.e, cup.s - table.s, cup.z - table.z]
            np.testing.assert_allclose(footing.rotation(table).inv().apply(difference), [1., 0., .6], atol=1e-9)
            delta = np.array([0., 0., 0., -.03])
            self.assertGreater(abs(footing.patches(table, delta)).max(), footing.LIMIT)

    def test_failure_keeps_existing_placements(self):
        with patch.object(streets, "OUT") as saved, patch.object(streets.frame, "write_json") as write, \
                patch.object(footing, "reseat", return_value=[("yard", "prop")]), \
                patch.object(verify_streets, "check", return_value=[]):
            saved.read_bytes.return_value = cache_data.dumps([])
            with self.assertRaisesRegex(SystemExit, "1 unsupported"):
                streets.main(["--reseat"])
            write.assert_not_called()
            saved.write_bytes.assert_not_called()

    def test_successive_moves_preserve_each_support_and_leave_cords_anchored(self):
        base = Item("pallet", 2., 3., .1, 32.)
        case = Item("case", 2.1, 3.1, .3, 18., base=0, kind="on")
        lid = Item("lid", 2.1, 3.1, .8, 68., base=1, kind="on")
        cord = Item("cord", 4., 5., 2., 0., base=0, kind="cord")
        items = [base, case, lid, cord]

        def local(parent, child):
            inv = footing.rotation(parent).inv()
            pos = inv.apply([child.e - parent.e, child.s - parent.s, child.z - parent.z])
            return np.r_[pos, (inv * footing.rotation(child)).as_matrix().ravel()]

        before = [local(base, case), local(case, lid)]
        footing.place(items, 0, -.05, 2.5, -1., .25, .12, 5.)
        footing.place(items, 0, .08, -1., 3., -.08, .18, -12.)
        np.testing.assert_allclose(before, [local(base, case), local(case, lid)], atol=1e-10)
        self.assertEqual((cord.e, cord.s, cord.z, cord.yaw), (4., 5., 2., 0.))

    def test_repeat_keeps_supported_stack_unchanged(self):
        table = Item("test", 0., 0., 0., 90.)
        table.pitch, table.roll = 1., 2.
        items = [table, Item("cup", 0., 1., .6, 120., base=0, kind="on")]
        before = cache_data.dumps(items)
        with patch.object(footing, "contacts", return_value=[({}, "yard", items, 0, np.array([.004]))]), \
                patch.object(footing, "soles", return_value=(np.zeros((1, 3)), np.array([0]))):
            self.assertEqual(footing.reseat([({}, "yard", None, items)]), [])
        self.assertEqual(before, cache_data.dumps(items))

    def test_a_new_site_is_seated_among_sites_that_keep_theirs(self):
        old, new = Item("old", 0., 0., 0., 0.), Item("new", 5., 5., 0., 0.)
        old.pitch, old.roll = 0., 0.
        asked = []

        def contact(built):
            asked.append([row[1] for row in built])
            return [({}, row[1], row[3], 0, np.array([0.])) for row in built]
        with patch.object(footing, "contacts", side_effect=contact), patch.object(footing, "soles", return_value=(np.zeros((1, 3)), np.array([0]))), \
                patch.object(footing, "points", side_effect=lambda lot, it: np.array([[it.e, it.s, it.z]])), patch.object(footing, "load") as ground, patch.object(footing, "lot_to_plan", side_effect=lambda lot, e, s: (e, s)):
            ground.return_value.top.side_effect = lambda xy: np.full(len(xy), .05)
            self.assertEqual(footing.reseat([({"yaw": 0., "floor": 0.}, "kept", None, [old]), ({"yaw": 0., "floor": 0.}, "fresh", None, [new])]), [])
        self.assertEqual(asked, [["kept"]])
        self.assertEqual(old.z, 0.)
        self.assertAlmostEqual(new.z, .05, places=4)


if __name__ == "__main__":
    unittest.main()
