"""Walk two-metre strips on both the visible and collision meshes in D4."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
from test_shuangjin_d4_approach import placed
from test_shuangjin_sites import landscape, placements, sj, surface, terrain


# Independent survey lines, in centimetres. The first coordinate is the
# travel axis. Each offset is the centre of the path at one station.
APPROACHES = (
    ("lantern porch", "Y", [-13225, -13120, -12782], [9427, 9428, 9430]),
    ("binding yard", "X", [9400, 10494], [-12782, -12782]),
    ("writing house", "Y", [-13041, -13000, -12740, -12176, -11828, -11400],
     [10503, 10503, 10457, 10452, 10418, 10410]),
    ("paper press", "X", [9870, 9982, 10499], [-12326, -12321, -12320]),
    ("bakery gate", "Y", [-13221, -13132, -13060, -12766, -11924, -11435],
     [12559, 12556, 12543, 12532, 12532, 12534]),
    ("delivery turn", "X", [11637, 12548], [-12502, -12502]),
    ("tea landing", "Y", [-11390, -11112, -10937, -10675, -10546], [9954, 9954, 9945, 9921, 9906]),
    ("painter", "Y", [-11388, -11000, -10856, -10625, -10456], [11436, 11431, 11436, 11465, 11496]),
)


class CourtApproaches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = placements(4)
        cls.height = terrain()
        cls.geometry = {}
        # Keep the street, the fixed trim and both eave mounts in the
        # section. Door travel is checked separately against the same kits.
        for k, r in cls.plan.items():
            if k != "Street_D4" and (r["ownerId"] not in sj.COURT_LOTS or r["spaceId"] or r["layer"] == "Door"):
                continue
            for kind, faces in placed(r).items():
                lo, hi = faces.min(axis=1), faces.max(axis=1)
                nearby = ((hi[:, 0] > 9000) & (lo[:, 0] < 13000) &
                          (hi[:, 1] > -13400) & (lo[:, 1] < -10100) &
                          (hi[:, 2] > 590) & (lo[:, 2] < 1400))
                cls.geometry.setdefault(kind, []).append(faces[nearby])
        for kind, parts in cls.geometry.items():
            faces = np.vstack(parts)
            cls.geometry[kind] = faces, faces.min(axis=1), faces.max(axis=1)

    def check_section(self, x, y, shape, geometry):
        points = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
        ground = landscape(self.height, points).max(axis=0)
        points[:, 2] = ground+55
        faces, low, high = geometry
        a, b = points[:, :2].min(axis=0), points[:, :2].max(axis=0)
        section = faces[((low[:, :2] <= b) & (high[:, :2] >= a)).all(axis=1)]
        floor = surface(section, points, 70)
        self.assertTrue(np.isfinite(floor).all(), "hole between stones")
        self.assertGreater(np.min(floor-ground), 0, "soil through a tread")
        profile = floor.reshape(shape)
        for axis in (0, 1):
            self.assertLessEqual(np.abs(np.diff(profile, axis=axis)).max(), 18.01, "high step")
        # Keep the test independent of a roof's presence above the street.
        # Check the lower faces of the soffit at the actual paving height.
        points[:, 2] = floor+140
        flip = (1, 1, -1)
        ceiling = surface(section[:, ::-1]*flip, points*flip, 139.99)
        self.assertFalse(np.isfinite(ceiling).any(), "blocked porch")

    def test_from_the_cross_to_all_six_doors(self):
        self.assertEqual(set(self.geometry), {"visible", "collision"})
        for name, axis, stations, offsets in APPROACHES:
            along = np.linspace(stations[0], stations[-1], (stations[-1]-stations[0])//5+2)
            span, t = np.meshgrid(np.linspace(-100, 100, 21), along)
            side = span+np.interp(t, stations, offsets)
            x, y = (t, side) if axis == "X" else (side, t)
            for kind, geometry in self.geometry.items():
                with self.subTest(route=name, surface=kind):
                    self.check_section(x, y, t.shape, geometry)

    def test_return_steps_catch_the_writing_house_shoulder(self):
        # The north bank rises 47 cm in a metre alongside the porch. Cross
        # the short returns at right angles as well as along the main climb.
        for kind, geometry in self.geometry.items():
            with self.subTest(surface=kind):
                x, y = np.meshgrid(np.arange(9970, 10346, 3), np.arange(-13016, -12868, 3))
                self.check_section(x, y, x.shape, geometry)
