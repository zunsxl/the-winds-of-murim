"""Measure the warehouse lights against the exported building, including its open stairwell."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.arch.landmarks.check_stairs import TIMBER
from tools.shuangjin.common import frame
from tools.shuangjin.dressing import footing, lampfit, streets, warehouse_lamps


class WarehouseLamps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes, rows = warehouse_lamps.placements()
        cls.lamps = [r for r in rows if r["kind"] == "Room"]
        cls.windows = [r for r in rows if r["kind"] == "Window"]
        lot = next(q for q in frame.load_city()["lots"] if q["id"] == "D2-01")
        cls.origin = frame.ue(lot["e"], lot["s"], lot["floor"])
        # Trace against the actual FBX around the west flight in lot metres, south positive.
        parts = ("Shell", "Interior", "Fixtures", "Roof")
        tris = np.concatenate([footing.triangles(frame.STAGE / f"Meshes/Landmarks/SM_CanalWarehouse_{part}.fbx")
                               for part in parts]) * [1, -1, 1]
        near = tris[:, :, 0].min(1) < -9.5
        staged = patch.object(streets, "shell_tris", return_value=tris[near])
        staged.start()
        cls.addClassCleanup(staged.stop)

    def local(self, row):
        return (np.array(row["at"]) - self.origin) / 100

    def test_cool_light_enters_through_west_openings(self):
        direct = [row for row in self.windows if "lumens" in row]
        self.assertEqual(len(direct), 3)
        for row in direct:
            x, y, z = self.local(row)
            self.assertAlmostEqual(x, -11.54)
            self.assertFalse(row["shadow"])
            self.assertGreaterEqual(row["kelvin"], 8000)
            yaw, pitch, outer = np.radians(row["cone"])
            # Even the outermost ray must turn away from the west wall.
            self.assertGreater(np.cos(yaw) * np.cos(pitch), np.sin(outer))
            self.assertLessEqual(pitch + outer, 0)
            self.assertLess(abs(y) + row["radius"] / 100, 6.5)
            self.assertGreater(z, 2.)

    def test_aisle_return_cannot_reach_the_outer_walls(self):
        for row in self.windows:
            if "diffuse" in row:
                x, y, z = self.local(row)
                yaw, pitch, angle = np.radians(row["cone"])
                self.assertLess(abs(y) + np.sin(angle) * row["radius"] / 100, 2.3)
                self.assertLess(pitch + angle, 0)
                self.assertLess(x * np.cos(yaw), 2)
                self.assertLess(abs(x + np.cos(yaw) * row["radius"] / 100), 9.4)

    def test_ribbed_lanterns_bear_on_the_posts_and_clear_the_load(self):
        self.assertEqual((len(self.meshes), len(self.lamps)), (2, 2))
        vertices, _ = footing.geometry(frame.STAGE / "Meshes/Street/SM_Lantern_Bracket.fbx")
        for mesh, lamp in zip(self.meshes, self.lamps):
            self.assertEqual((mesh["owner"], lamp["owner"]), ("D2-01", "D2-01"))
            self.assertEqual((mesh["mesh"], mesh["yaw"]), ("SM_Lantern_Bracket", -90))
            self.assertFalse(mesh["solid"] or mesh["shadow"])
            self.assertTrue(mesh["dry"] and lamp["shadow"])
            self.assertEqual(lamp["kind"], "Room")
            at = self.local(mesh)
            d = streets.ray("D2-01", at + [.1, 0, 0], [-1, 0, 0])
            self.assertAlmostEqual(d, .1, delta=.01)
            np.testing.assert_allclose(self.local(lamp) - at, [.46, 0, -.55], atol=.001)
            # The stair ascends north. Test under the northernmost edge of each lantern.
            start = at + [.46, -vertices[:, 0].max(), vertices[:, 2].min()]
            self.assertGreater(streets.ray("D2-01", start, [0, 0, -1]), 3.2)

    def test_light_reaches_the_treads_and_both_landings_at_half_weight(self):
        _, x, y, _, bottom, top, count, going = next(f for f in TIMBER if f[0] == "CanalWarehouse_Interior")
        for step in range(count + 1):
            tread = np.array([x, -y - (step - .5) * going, bottom + (top - bottom) * step / count + .01])
            lux = 0
            for lamp in self.lamps:
                to_light = self.local(lamp) - tread
                distance = np.linalg.norm(to_light)
                if streets.ray("D2-01", tread, to_light / distance, distance) is None:
                    lux += lampfit.lux(lamp["lumens"] * .5, lamp["radius"] / 100, distance**2, to_light[2] / distance)
            self.assertGreaterEqual(lux, lampfit.ROUTE, f"dark at step {step}")


if __name__ == "__main__":
    unittest.main()
