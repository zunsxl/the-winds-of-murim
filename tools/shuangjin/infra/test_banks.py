"""Regression checks at the two stair mouths on BK-11, without a DCC or a mesh cache."""
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import banks, kit
from tools.shuangjin.survey import ground


class QuayStairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = frame.load_city()
        bank = next(b for b in cls.city["banks"] if b["id"] == "BK-11")
        cls.runs = banks.Run(bank["line"]).straight(bend=24, longest=55)

    def test_water_stair_reaches_a_level_sill_between_the_returns(self):
        stair = next(s for s in self.city["streets"] if s["id"] == "ST-55b")
        a, b = np.asarray(stair["points"][-2:])
        ax = kit.Axis(*a[:2], *(b - a)[:2])
        quay, m = self.runs[4], kit.Mesh("landing")
        spans, top = banks.water_stair_mouth(m, self.city, quay, ground.height, np.random.default_rng(36))
        half = stair["width"] / 2
        for start, end in spans:
            u = np.linspace(start, end, 256)
            side = ax.local(quay.at(u, 0, top(u)))[:, 1]
            self.assertGreater(np.min(abs(side)), half)
        x, y, z = ax.local(np.vstack(m.v)).T
        path = abs(y) < half - .02
        self.assertLessEqual(z[path].max(), b[2])
        sill = path & (abs(z - b[2]) <= .01)
        toe = ax.local(kit.P(*b))[0]
        self.assertLess(x[sill].min(), toe)
        self.assertGreater(x[sill].max(), toe)

    def test_haul_coping_beds_below_the_head_and_recovers_beyond_the_cheeks(self):
        quay = self.runs[9]
        u = np.linspace(0., quay.len, 512)
        side = abs(banks.haul_axis().local(quay.at(u, 0, 0))[:, 1])
        cap = banks.haul_quay_top(quay, u)
        half = banks.HAUL["width"] / 2
        self.assertLess(cap[side <= half].max(), banks.HAUL["top"] - .02)
        beyond = side > half + 2.
        np.testing.assert_allclose(cap[beyond], quay.top(u[beyond]))


    def test_grit_behind_the_quay_stones_meets_the_paved_grit_and_never_the_top(self):
        quay = self.runs[10]
        top = quay.top
        m = kit.Mesh("bed")
        banks.bedding(m, quay, top, 0., quay.len, 350)
        p = np.vstack(m.v)
        self.assertEqual(m.slots, ["Gravel"])
        n = np.array([np.cross(p[f[1]] - p[f[0]], p[f[2]] - p[f[0]]) for f in m.faces])
        flat = p.reshape(8, -1, 3)[1:-1]
        u = np.linspace(0., quay.len, flat.shape[1])
        below = np.array([float(top(a)) for a in u]) - flat[:, :, 2]
        self.assertGreater(below.min(), .005)  # no lip to trip on, no grit on the stones
        self.assertLess(below.max(), .050)
        self.assertGreater(n[:, 2].min(), -1e-9)  # faces up


if __name__ == "__main__":
    unittest.main()
