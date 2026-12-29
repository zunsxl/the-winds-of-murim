"""Check the three brackets against the exported landmarks and surveyed rooms."""
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import footing, lampfit, passage_lamps, shells, streets


class PassageLamps(unittest.TestCase):
    # Landmark and minimum headroom over the highest surface under each shade.
    sites = {"D3-02_StairFoot": ("PortGuildhall", 3.27),
             "D4-01_Landing": ("GrandTeahouse", 2.58),
             "D2-01_Storage": ("CanalWarehouse", 2.61)}

    @classmethod
    def setUpClass(cls):
        cls.lots = {lot["id"]: lot for lot in frame.load_city()["lots"]}
        cls.meshes, cls.rows = passage_lamps.placements()

    def test_only_the_three_passages_get_warm_practicals(self):
        self.assertCountEqual([mesh["room"] for mesh in self.meshes], self.sites)
        self.assertEqual([r["room"] for r in self.rows], [m["room"] for m in self.meshes])
        for mesh, row in zip(self.meshes, self.rows):
            self.assertEqual(mesh["mesh"], "SM_Lantern_Bracket")
            self.assertEqual(mesh["owner"], row["owner"])
            self.assertTrue(mesh["dry"])
            self.assertFalse(mesh["solid"] or mesh["shadow"] or row["shadow"])
            self.assertEqual((row["kind"], row["kelvin"], row["sourceRadius"]), ("Room", 3000, 14))

    def test_plate_bears_on_timber_and_the_pool_reaches_the_walk(self):
        vertices, _ = footing.geometry(frame.STAGE / "Meshes/Street/SM_Lantern_Bracket.fbx")
        for mesh, row in zip(self.meshes, self.rows):
            with self.subTest(room=row["room"]):
                name, clearance = self.sites[row["room"]]
                lot = self.lots[row["owner"]]
                room, *source = lampfit.room_of(lot, row)
                self.assertEqual(room["id"], row["room"])
                _, *mount = lampfit.room_of(lot, mesh)
                at = np.array(mount)
                yaw = math.radians(mesh["yaw"] - lot["yaw"])
                out = np.array([-math.sin(yaw), math.cos(yaw), 0])
                across = np.array([math.cos(yaw), math.sin(yaw), 0])
                shade = at + .46 * out
                shift = .15 if row["room"] == "D3-02_StairFoot" else 0
                np.testing.assert_allclose(source - shade, [0, shift, -.55], atol=.001)

                # Keep nearby triangles in lot metres, south positive, including the built-in racks.
                parts = ("Shell", "Interior", "Fixtures", "Roof")
                tris = np.concatenate([footing.triangles(frame.STAGE / f"Meshes/Landmarks/SM_{name}_{part}.fbx")
                                       for part in parts]) * [1, -1, 1]
                near = ((tris.min(1) < at + 2) & (tris.max(1) > at - [2, 2, 5])).all(1)
                with patch.object(streets, "shell_tris", return_value=tris[near]):
                    for side in (-1, 1):
                        for height in (-.22, .10):
                            corner = at + side * .035 * across + [0, 0, height]
                            distance = streets.ray(lot["id"], corner + .1 * out, -out)
                            self.assertAlmostEqual(distance, .1, delta=.01)
                    for edge in (-1, 0, 1):
                        low = shade + edge * vertices[:, 0].max() * across + [0, 0, vertices[:, 2].min()]
                        self.assertGreater(streets.ray(lot["id"], low, [0, 0, -1]), clearance)
                    axis = self.axis(lot, row)
                    reach = row["radius"] / 100
                    distance = streets.ray(lot["id"], source, axis, reach)
                    self.assertIsNotNone(distance)
                    self.assertAlmostEqual(source[2] + distance * axis[2], room["floor"], delta=.01)
                    solid_angle = math.tau * (1 - math.cos(math.radians(row["cone"][2])))
                    falloff = (1 - (distance / reach) ** 4) ** 2
                    lux = row["lumens"] * .24 * -axis[2] * falloff / (solid_angle * distance ** 2)
                    target = .90 if row["room"] == "D3-02_StairFoot" else .33
                    self.assertAlmostEqual(lux, target, delta=.01)

    @staticmethod
    def axis(lot, row):
        yaw, pitch, _ = row["cone"]
        yaw, pitch = math.radians(yaw - lot["yaw"]), math.radians(pitch)
        return (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))

    def test_unshadowed_cones_end_before_adjacent_rooms(self):
        for row in self.rows:
            with self.subTest(room=row["room"]):
                lot = self.lots[row["owner"]]
                room, x, y, z = lampfit.room_of(lot, row)
                reach = row["radius"] / 100
                yaw, pitch, half = row["cone"]
                self.assertTrue(-180 <= yaw <= 180 and 0 < half < -pitch < 90)
                dx, dy, _ = self.axis(lot, row)
                x0, y0, x1, y1 = room["rect"]
                if row["room"] == "D3-02_StairFoot":
                    # The surveyed rectangle ends at the first tread. The open
                    # return flight continues north to the half landing, with
                    # the seal room partition to the west (guildhall.build).
                    x0, y0 = 10.27, -6.47
                    self.assertGreater(x + math.tan(math.radians(90 + pitch)) * z, 12.54)
                # Turn the axis toward each wall by the outer half-angle for maximum reach.
                for gap, dot in ((x - x0, -dx), (x1 - x, dx), (y - y0, -dy), (y1 - y, dy)):
                    angle = max(0, math.acos(dot) - math.radians(half))
                    self.assertGreater(gap, reach * max(0, math.cos(angle)))
                for below in shells.published()[lot["id"]]["rooms"]:
                    a, b, c, d = below["rect"]
                    if below["storey"] < room["storey"] and max(x0, a) < min(x1, c) and max(y0, b) < min(y1, d):
                        self.assertGreater(z - reach, below["floor"] + below["ceiling"])


if __name__ == "__main__":
    unittest.main()
