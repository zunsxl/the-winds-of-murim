"""SJ-04 west wall regressions on the staged render meshes."""
import json
import unittest

import numpy as np

from tools.shuangjin.arch.check_stairs import read_faces
from tools.shuangjin.common.frame import STAGE


def mesh(group, name):
    rows = json.loads((STAGE / f"Manifest/{group}.json").read_text(encoding="utf-8"))["meshes"]
    row = next(r for r in rows if r["name"] == name)
    faces, slots = read_faces(row, np.eye(3))
    return {material: faces[slots == i] for i, material in enumerate(row["slots"])}


class HallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hall = mesh("Landmarks", "SM_MartialHall_Interior")
        cls.leaf = mesh("Doors", "SM_Door_Slide_120")

    def test_transoms_seat_in_headers(self):
        # Intersect the timber with horizontal planes just inside both
        # headers and at the middle rail. Each cut must cover all six bays.
        timber = self.hall["Timber_Dark"]
        wall = timber[(abs(timber[:, :, 0] + 5) < .25).all(1)]
        for z in (3.0301, 3.265, 3.4999):
            spans = []
            for panel in wall[(wall[:, :, 2].min(1) < z) & (wall[:, :, 2].max(1) >= z)]:
                y = [a[1] + (z - a[2]) * (b[1] - a[1]) / (b[2] - a[2])
                     for a, b in zip(panel, np.roll(panel, 1, axis=0)) if min(a[2], b[2]) < z <= max(a[2], b[2])]
                spans.append((min(y), max(y)))
            end = -11.8
            for a, b in sorted(spans):
                self.assertLessEqual(a, end + .00001, f"daylight slit at y={end:.4f}, z={z}")
                end = max(end, b)
            self.assertGreaterEqual(end, 11.8)

    def test_room_side_retaining_strips(self):
        for panel, axis, origin, expected in ((self.hall, 0, -5, 60), (self.leaf, 1, 0, 52)):
            timber = panel["Timber_Dark"]
            self.assertNotIn("Paper_Plain", list(panel))
            paper = panel["Paper_Window"][:, :, axis].max() - origin
            depth = timber[:, :, axis] - origin
            strips = timber[((depth > paper) & (abs(depth - .022) < .0006)).all(1)]
            self.assertEqual(len(strips), expected)
            normals = np.cross(strips[:, 1] - strips[:, 0], strips[:, 3] - strips[:, 0])
            self.assertTrue((normals[:, axis] > 0).all())

    def test_sliding_leaf_sweep(self):
        # Both west-facing leaves travel 1.65 m outwards along local Y.
        # The sweep includes pulls, bottom stiles and the sill underfoot.
        leaf = np.concatenate(list(self.leaf.values()))[:, :, [1, 0, 2]]
        half_run = .6 + 1.65
        lo = leaf.min((0, 1)) + [-4.84, -half_run, 0]
        hi = leaf.max((0, 1)) + [-4.84, half_run, 0]
        for slot, faces in self.hall.items():
            overlap = ((faces.min(1) < hi) & (faces.max(1) > lo)).all(1)
            self.assertFalse(overlap.any(), f"{slot} enters the leaf sweep")
