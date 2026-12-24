"""Read back the built approach from the arch through the training-court gate."""

from math import ceil
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("art", "dcc", "ue_import")]
import shuangjin_common as sj
from build_shuangjin_scenes import terrain
from lint_art import connection_errors
from regions.shuangjin.d4.courses import SET_STONES, installed_courses
from shuangjin_street_levels import COURSES
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import feet, landscape, mesh, placements, surface, triangles, world


def paired_leaves(pose, fraction=1):
    """The secondary leaf is generated at assembly, about the opposite pivot."""
    door = sj.read_json(ROOT / "Content/Data/ShuangjinDoors.json")["variants"]["DoubleHinged"]
    yaw = pose["yawDeg"]
    far = sj.transform_cm((door["clearWidthCm"], 0, 0), pose["locationCm"], yaw)
    angle = pose["hingeSign"] * door["openAngleDeg"] * fraction
    yield dict(pose, yawDeg=yaw+angle)
    yield dict(pose, locationCm=far, yawDeg=yaw+180-angle)


def placed(pose):
    return {kind: world(faces, pose) for kind, faces in triangles(mesh(pose["variant"])) if faces.size}


def samples(xs, ys, z):
    return np.array([(x, y, z) for x in xs for y in ys], dtype=float)


class MartialApproach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        district = placements(4)
        cls.height = terrain()
        cls.street = placed(district["Street_D4"])
        cls.statue = district["CONN_D4_052"]
        cls.gate = district["LM_MartialHall_Door_01"]
        # Include the arch, columns, both parts of the shell and the actual
        # articles on the edges of the approach, in their world transforms.
        parts = [cls.street]
        doors = [placed(leaf) for leaf in paired_leaves(cls.gate)]
        for key, pose in district.items():
            x, y, _ = pose["locationCm"]
            if 8350 <= x <= 11300 and 7150 <= y <= 11200 and key != cls.gate["id"]:
                parts.append(placed(pose))
        cls.fixed = {}
        cls.faces = {}
        for kind in ("visible", "collision"):
            faces = np.concatenate([p[kind] for p in parts if kind in p])
            here = ((faces.max(axis=1) >= (8600, 7500, 720)) &
                    (faces.min(axis=1) <= (10800, 10900, 1360))).all(axis=1)
            cls.fixed[kind] = faces[here]
            cls.faces[kind] = np.concatenate([faces[here], *(leaf[kind] for leaf in doors)])

    def assert_clear(self, lo, hi):
        """Conservative volume check, including vertical edges between rays."""
        for kind, faces in self.faces.items():
            hit = ((faces.min(axis=1) < hi) & (faces.max(axis=1) > lo)).all(axis=1)
            self.assertFalse(hit.any(), (kind, lo, hi, faces[hit][:1]))

    def walking_surface(self, points, *, during_swing=False):
        ground = landscape(self.height, points)
        floors = []
        # Do not keep a second, fully open handle in the swept volume.
        surroundings = self.fixed if during_swing else self.faces
        for faces in surroundings.values():
            top = np.maximum(ground, surface(faces, points, 165))
            self.assertTrue(np.isfinite(top).all())
            floors.append(top)
        np.testing.assert_allclose(*floors, rtol=0, atol=1.001)
        return np.stack(floors)

    def test_arch_to_landing(self):
        self.assert_clear((8860, 9100, 799), (9477.9, 9300, 1118))
        floor = self.walking_surface(samples(np.arange(8820, 9478, 5), range(9100, 9301, 10), 798))
        self.assertLessEqual(np.abs(np.diff(floor.reshape(2, 2, -1, 21), axis=2)).max(), 18)
        heights = []
        for i in range(9):
            x = 9478 + 38*i
            z = 797.46875 + (950-797.46875)*(i+1)/9
            # Check the whole tread and the clear 200 cm centre of each rise.
            points = samples(x+np.array([1, 10, 19, 28, 37]), range(9010, 9391, 5), z)
            tread = self.walking_surface(points)
            np.testing.assert_allclose(tread, z, rtol=0, atol=.8)
            self.assert_clear((x+.05, 9100, z+.05), (x+37.95, 9300, z+320))
            heights.append(tread)
        rises = np.diff(np.stack(heights), axis=0)
        self.assertTrue(np.all((rises > 15) & (rises <= 18)))
        self.assert_clear((9783, 9100, 951), (9983, 9300, 1270))

    def test_sill_and_signed_pair(self):
        self.assertEqual(self.gate["variant"], "SM_Door_DoubleHinged_01")
        self.assertEqual(self.gate["hingeSign"], 1)
        self.assertEqual(self.gate["locationCm"], [10050, 9320, 950])
        # Do not let the landmark's own sill mask a missing street contact.
        street = "SM_Street_D4_Connections"
        target = {"Sill_LM_MartialHall": (10050, 9200, 950)}
        self.assertEqual(connection_errors(mesh(street), street, target, 1), [])
        self.assert_clear((9983, 9120, 951), (10220, 9280, 1239.9))
        floor = self.walking_surface(samples(np.arange(9820.5, 10401, 2), range(9120, 9281, 10), 950))
        np.testing.assert_allclose(floor, 950, rtol=0, atol=1.001)
        # Follow both lower edges from fully closed to fully open. A high
        # plaza slab must fail even if it catches only the end of a leaf.
        rims = np.vstack([feet(leaf) for f in np.linspace(0, 1, 43)
                          for leaf in paired_leaves(self.gate, f)])
        np.testing.assert_allclose(rims[:, 2], 950, rtol=0, atol=.01)
        floor = self.walking_surface(rims, during_swing=True)
        self.assertLessEqual(floor.max(), 950.01)
        self.assertGreaterEqual(floor.min(), 948.99)

    def test_walk_returns_to_the_hillside(self):
        # The three strips overlap at both transitions. Keep full clearance
        # between the guardian and the low corner of the adjacent lantern.
        for y0, y1, x in ((7604, 8818, 9787), (8767, 8966, 9799), (8912, 10796, 9787)):
            self.assert_clear((x, y0+.05, 951), (x+200, y1-.05, 1270))
            floor = self.walking_surface(samples(range(x, x+201, 10), np.arange(y0+.5, y1, 8), 950))
            np.testing.assert_allclose(floor, 950, rtol=0, atol=1)
        for y in (7605, 10595):
            self.assert_clear((9785, y, 951), (10700, y+200, 1270))
            xs = np.arange(9785.5, 10711, 5)
            floor = self.walking_surface(samples(xs, range(y, y+201, 10), 950))
            levels = floor.reshape(2, 2, len(xs), -1)
            self.assertLessEqual(np.abs(np.diff(levels, axis=2)).max(), 18)
            self.assertLessEqual(np.abs(np.diff(levels, axis=3)).max(), 18)

    def test_guardian_has_a_bearing_and_no_intersection(self):
        rim = feet(self.statue)
        self.assertGreaterEqual(len(rim), 4)
        np.testing.assert_allclose(rim[:, 2], 822, atol=.01)
        for kind, statue in placed(self.statue).items():
            road = self.street[kind]
            # Query the actual bearing under the cornice at each rim vertex.
            np.testing.assert_allclose(surface(road, rim, 1), rim[:, 2], atol=.01)
            self.assertFalse(_bvh_tris_intersect(road, statue+[0, 0, .02]), kind)

    def test_permanent_display_beds(self):
        centres = []
        beds = 0
        for key in SET_STONES:
            for frame, yaw, (l, r, a, b) in installed_courses(key, COURSES[key]):
                beds += 1
                # The exact midpoint often falls on a chamfered joint.
                # Check every stone at its full bearing height instead.
                nx, ny = ceil((r-l)/92), ceil((b-a)/52)
                for i in range(nx):
                    for j in range(ny):
                        p = l+(r-l)*(i+.5)/nx, a+(b-a)*(j+.5)/ny, 0
                        centres.append(sj.transform_cm(p, frame, yaw))
        self.assertEqual(beds, 37)
        points = np.asarray(centres)
        for kind, faces in self.street.items():
            # Find each flat, installed face. The sloping landscape skin at
            # STL_D4_049 is 2.7 mm above one corner of the first course.
            exact = surface(faces, points, .01)
            np.testing.assert_allclose(exact, points[:, 2], rtol=0, atol=.01, err_msg=kind)


if __name__ == "__main__":
    unittest.main()
