"""SJ-04 regressions, on the hall as built in memory and as exported.

StagedHall fails until SM_MartialHall_Interior and both SM_Door_Slide_120 leaves have been exported from the current source.
"""
import json
import unittest

import numpy as np

from tools.shuangjin.arch import doors
from tools.shuangjin.arch.check_stairs import read_faces
from tools.shuangjin.arch.landmarks import hall
from tools.shuangjin.common.frame import STAGE


def mesh(group, name):
    rows = json.loads((STAGE / f"Manifest/{group}.json").read_text(encoding="utf-8"))["meshes"]
    row = next(r for r in rows if r["name"] == name)
    faces, slots = read_faces(row, np.eye(3))
    return {material: faces[slots == i] for i, material in enumerate(row["slots"])}


def built(m):
    """The same quads by material, from a mesh that has not been exported."""
    v = np.vstack(m.v)
    return {slot: v[np.array([f for f, k in zip(m.faces, m.fmat) if k == i and len(f) == 4])] for i, slot in enumerate(m.slots)}


class HallChecks:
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
        for panel, axis, origin, expected in ((self.hall, 0, -5, 60), *((leaf, 1, 0, 62) for leaf in self.leaves)):
            timber = panel["Timber_Dark"]
            self.assertNotIn("Paper_Plain", list(panel))
            paper = panel["Paper_Window"][:, :, axis].max() - origin
            depth = timber[:, :, axis] - origin
            strips = timber[((depth > paper) & (abs(depth - .022) < .0006)).all(1)]
            self.assertEqual(len(strips), expected)
            normals = np.cross(strips[:, 1] - strips[:, 0], strips[:, 3] - strips[:, 0])
            self.assertTrue((normals[:, axis] > 0).all())

    def test_paper_stands_behind_a_leaving_figure(self):
        # From the open exit camera a 92 cm kickboard hid the lower half of a dark robe. Only the lock rail may break the paper.
        for leaf in self.leaves:
            paper = leaf["Paper_Window"][:, :, 2]
            sheets = sorted((float(a), float(b)) for a, b in {(round(q.min(), 3), round(q.max(), 3)) for q in paper if np.ptp(q) > .4})
            self.assertEqual(len(sheets), 2)
            self.assertLess(sheets[0][0], .45)
            self.assertLess(sheets[1][0] - sheets[0][1], .19)
            self.assertGreater(sheets[1][1], 2.4)

    def test_skirtings_stand_on_the_floor(self):
        # They started 4 cm up and showed a strip of plaster beneath, on the partitions at y = -8 and 8.
        timber = self.hall["Timber_Dark"]
        lo, hi = timber.min(1), timber.max(1)
        for y in (-8.1, -7.9, 7.9, 8.1):
            for x in (-4, 3):
                run = (lo[:, 0] < x) & (hi[:, 0] > x) & (lo[:, 1] < y) & (hi[:, 1] > y) & (hi[:, 2] < .25)
                self.assertTrue(run.any())
                self.assertLessEqual(lo[run, 2].min(), 0, f"skirting hovers at x={x}, y={y}")

    def test_no_rail_behind_the_robes(self):
        # Indoors the plaster bays run clear from the skirting to the pegs. The veranda keeps its dado rail.
        timber = self.hall["Timber_Dark"]
        lo, hi = timber.min(1), timber.max(1)
        for y in (-6, 6):
            across = (lo[:, 1] < y) & (hi[:, 1] > y) & (hi[:, 2] > .25) & (lo[:, 2] < 1.5)
            self.assertFalse((across & (lo[:, 0] > -4.95) & (hi[:, 0] < -4.8)).any())
            self.assertTrue((across & (lo[:, 0] > -5.2) & (hi[:, 0] < -5.05)).any())


class BuiltHall(HallChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hall = built(hall.build().parts["Interior"])
        leaves = {m.name: built(m) for m in doors.leaves()}
        cls.leaves = [leaves["SM_Door_Slide_120"], leaves["SM_Door_Slide_120_L"]]


class StagedHall(HallChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hall = mesh("Landmarks", "SM_MartialHall_Interior")
        cls.leaves = [mesh("Doors", "SM_Door_Slide_120"), mesh("Doors", "SM_Door_Slide_120_L")]


if __name__ == "__main__":
    unittest.main()
