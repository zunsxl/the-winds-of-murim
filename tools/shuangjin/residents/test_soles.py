"""Footprint fits and the table used by the stationary residents. No editor required."""
import json
import re
import unittest

import numpy as np

from tools.shuangjin.residents import bodies, soles


class Soles(unittest.TestCase):
    def test_translation_orientation_and_uneven_vertex_density(self):
        angles = np.radians(np.arange(360))
        circle = 4.3 * np.column_stack((np.cos(angles), np.sin(angles)))
        for angle in (-42, 0, 28):
            axis = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
            heel = np.array([-4., 13.])
            toe = heel + 17.2 * axis
            points = np.vstack((heel + circle, toe + circle, np.repeat([toe + circle[0]], 300, axis=0)))
            np.testing.assert_allclose(soles.fit(points), [*heel, *toe, 4.3], atol=1e-7)

    def test_a_point_and_a_badly_misshapen_shoe_are_refused(self):
        with self.assertRaisesRegex(ValueError, "Degenerate"):
            soles.fit(np.zeros((3, 2)))
        with self.assertRaisesRegex(ValueError, "single contact"):
            soles.fit(np.array([[-12., -8.], [-12., 8.], [16., 0.]]))

    def test_ids_sides_and_receiver_bounds(self):
        text = soles.HEADER.read_text(encoding="utf-8")
        cast = json.loads(bodies.OUT.read_text(encoding="utf-8"))["people"]
        ids = {row["id"]: name for name, row in cast.items()}
        entries = re.findall(r"(\{\{.*?\}\}), // (\d\d)_(\w+)", text)
        self.assertEqual([(int(i), key) for _, i, key in entries], sorted(ids.items()))
        for entry, i, _ in entries:
            shoes = np.array(re.findall(r"-?\d+\.\d+", entry), float).reshape(2, 5)
            for side, (hx, hy, tx, ty, radius) in zip((-1, 1), shoes):
                self.assertTrue(hx < tx and min(side * hy, side * ty) > 0 and radius > 0, i)
                # The full attenuation extends 5.6 cm beyond the outline, plus up to 3.8 cm on lift.
                self.assertLess(max(abs(hx), abs(tx)) + radius + 9.4, 40, i)
                self.assertLess(max(abs(hy), abs(ty)) + radius + 9.4, 55, i)

    def test_derived_from_delivered_work_poses(self):
        paths = list(bodies.GLB.glob("SK_SJ2_[012][0-9]_*.glb"))
        if not paths or any(p.stat().st_size < 1024 for p in paths):
            self.skipTest("Posed GLBs are unavailable or Git LFS pointers")
        self.assertEqual(soles.header(), soles.HEADER.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
