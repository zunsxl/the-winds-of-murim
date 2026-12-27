"""No registered camera and no recorded walk may stand in something solid. Reads the staged meshes, no Unreal."""
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.engine import solids


def block(low, high):
    """The twelve triangles of an upright box."""
    x, y, z = zip(low, high)
    p = np.array([[a, b, c] for c in z for b in y for a in x], float)
    quads = ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))
    return np.array([p[[q[0], *pair]] for q in quads for pair in (q[1:3], q[2:4])])


class SolidPieces(unittest.TestCase):
    """One piece 1 m wide, 60 cm deep and 90 cm high, once as a hull and once as an open surface."""
    KNOWN = {"SM_Box": dict(name="SM_Box", file="Manifest/Houses.json", collision="hulls", min=[-.5, -.3, 0], max=[.5, .3, .9])}

    def hits(self, point, radius=10., rays=(), collision="hulls", **row):
        faces = block((-50, -30, 0), (50, 30, 90))
        known = {"SM_Box": dict(self.KNOWN["SM_Box"], collision=collision)}
        owner = np.full(len(faces), 0 if collision == "hulls" else -1)
        with patch.object(solids, "collision", return_value=(faces, owner)):
            return solids.hits([("eye", point, radius, rays)], 1, [dict(dict(mesh="SM_Box", at=[0, 0, 0]), **row)], known)

    def test_inside_a_hull_is_solid_however_far_its_faces_are(self):
        self.assertEqual(self.hits((0, 0, 45)), [("eye", "SM_Box", 40.)])
        self.assertEqual(self.hits((0, 0, 45), collision="complex"), [])      # a surface only stops what touches it
        self.assertEqual(self.hits((0, 25, 45), collision="complex"), [("eye", "SM_Box", 5.)])
        self.assertEqual(self.hits((0, 0, 45), solid=False), [])
        self.assertEqual(self.hits((0, 39, 45)), [("eye", "SM_Box", 1.)])
        self.assertEqual(self.hits((0, 41, 45)), [])

    def test_rays_find_what_stands_close_in_front_of_the_lens(self):
        self.assertEqual(self.hits((0, 65, 45), rays=((0, -1, 0),)), [("eye", "SM_Box", 5.)])
        self.assertEqual(self.hits((0, 65, 45), rays=((0, 1, 0),)), [])
        self.assertEqual(self.hits((0, 71, 45), rays=((0, -1, 0),)), [])

    def test_position_turn_tilt_and_scale_of_the_piece_count(self):
        self.assertEqual(self.hits((1000, 545, 45), at=[1000, 500, 0], yaw=90)[0][2], 15.)
        self.assertEqual(self.hits((1000, 545, 45), at=[1000, 500, 0]), [])
        self.assertTrue(self.hits((0, 0, 170), scale=2))
        self.assertTrue(self.hits((0, 0, 170), scale=[1, 1, 2]))
        self.assertEqual(self.hits((90, 0, 170), scale=[1, 1, 2]), [])
        # FRotationMatrix: a positive pitch lifts X, a positive roll lowers Y.
        self.assertEqual(np.round(solids.axes(dict(pitch=90))[0], 6).tolist(), [0, 0, 1])
        self.assertEqual(np.round(solids.axes(dict(roll=90))[1], 6).tolist(), [0, 0, -1])
        self.assertEqual(np.round(solids.axes(dict(yaw=90))[0], 6).tolist(), [0, 1, 0])


class RegisteredCameras(unittest.TestCase):
    def test_no_camera_and_no_walk_stands_in_something_solid(self):
        from tools.shuangjin.engine import motion_pass, views
        cameras, flights = solids.cameras(), solids.flights()
        self.assertEqual({name for name, *_ in cameras}, {*views.VIEWS, *views.STUDIES})
        started = {key.removesuffix(" start") for key, *_ in flights if key.endswith(" start")}
        self.assertLessEqual({*motion_pass.CITY_ROUTES, "port-still", "port-moving"}, started)
        self.assertGreater(len(flights), 4000)
        # The first two of these stopped the craft set: 50 and 100 cm from an old aim point on a shop counter.
        aim, line = (132.4988, 259.8565, 4.7097), (-.1743, .8894, .4226)
        old = []
        for reach in (.5, 1., 2., 3.):
            e, s, h = (a + d * reach for a, d in zip(aim, line))
            x, y, z = solids.world_cm(e, s, h)
            old.append(solids.lens(f"old {reach} m", x, y, z, math.degrees(math.atan2(-line[1], -line[0])), -25.))
        found = solids.hits([*cameras, *flights, *old])
        self.assertEqual({key for key, *_ in found if key.startswith("old")}, {"old 0.5 m", "old 1.0 m"})
        self.assertEqual([hit for hit in found if not hit[0].startswith("old")], [])


if __name__ == "__main__":
    unittest.main()
