"""The grit beside a lane without a kerb reaches the edge of the cut, so no pits lie between the paving and the soil."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, streets
from tools.shuangjin.infra import stone as st
from tools.shuangjin.survey import ground

TILE = (4, 7)                                    # ST-49 crosses it on a diagonal
BOX = (240., 383., 244., 388.)                   # the stretch where the pits were seen
STONE = np.array([[235., 379.], [235.6, 379.], [235.6, 379.6], [235., 379.6]])


class RimTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = frame.load_city(), ground.load()
        cls.lane = next(t for t in cls.city["streets"] if t["id"] == "ST-49")

    def tile(self):
        """One stone away from the edge on a coarse sheet that dives into the soil over one cell, as the main sheet does."""
        m = kit.Mesh("tile")
        top = np.column_stack([STONE[:, 0] - 225., 275. - STONE[:, 1], self.g.surface(*STONE.T)[0]])
        st.slabs(m, top[None, ::-1], .1, "Stone_Paver")
        k = 50 / round(50 / .36)
        e, s = np.meshgrid(200 + k * np.arange(96, 140), 350 + k * np.arange(75, 120), indexing="ij")
        level, zone = self.g.surface(e, s)
        z = np.where(np.isin(zone, (3, 5)), level - .013, level - .24)
        i = np.arange(e.size).reshape(e.shape)
        quads = np.stack([i[:-1, 1:], i[1:, 1:], i[1:, :-1], i[:-1, :-1]], -1).reshape(-1, 4)
        m.add(np.column_stack([e.ravel() - 225., 275. - s.ravel(), z.ravel()]), quads.tolist(), "Gravel")
        m.v, m.c = [np.vstack(m.v)], [np.vstack(m.c)]
        return m

    def laid(self):
        m = self.tile()
        old, faces = m.v[0].copy(), list(m.faces)
        streets.bed_rim(m, self.city, *TILE, [STONE], streets.Shelter(self.city), [])
        streets.bury_grit(m, self.city)
        return m, old, faces

    def test_the_bed_holds_its_level_out_to_the_shallow_part_of_the_cut(self):
        e, s = (k.ravel() for k in np.meshgrid(np.arange(BOX[0], BOX[2], .05), np.arange(BOX[1], BOX[3], .05)))
        level, zone = self.g.surface(e, s)
        p = np.stack([e, s], 1)
        inside = -streets.Strip(self.lane["points"], self.lane["width"]).sdf(p)
        rim = (zone == 3) & (inside > ground.RIM) & (inside < .4)
        self.assertGreater(rim.sum(), 100)
        before, after = (level[rim] - streets.grit_level(m, p[rim]) for m in (self.tile(), self.laid()[0]))
        self.assertGreater((before > .06).sum(), 50)               # the pits, as the main sheet leaves them
        self.assertLess(after.max(), .06)
        self.assertGreater(after.min(), 0.)

    def test_the_strip_ends_in_a_line_along_the_lane_and_not_in_the_soil(self):
        m, old, faces = self.laid()
        v = np.vstack(m.v)[len(old):]
        p = np.column_stack([v[:, 0] + 225., 275. - v[:, 1]])
        p = p[(p[:, 0] > BOX[0]) & (p[:, 0] < BOX[2]) & (p[:, 1] > BOX[1]) & (p[:, 1] < BOX[3])]
        out = streets.Strip(self.lane["points"], self.lane["width"]).sdf(p)
        self.assertGreater(len(p), 500)
        self.assertLess(out.max(), 1e-6)
        self.assertGreater((np.abs(out + .03) < .002).sum(), 100)  # the corners that were drawn back, 3 cm inside the edge
        flat = np.array([np.vstack(m.v)[list(f)] for f in m.faces[len(faces):] if len(f) == 3])
        self.assertTrue((np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0])[:, 2] > 0).all())   # none is turned over

    def test_stones_and_the_main_sheet_do_not_change(self):
        m, old, faces = self.laid()
        self.assertLess(np.abs(np.vstack(m.v)[:len(old), :2] - old[:, :2]).max(), 1e-12)
        self.assertLess((np.vstack(m.v)[:len(old), 2] - old[:, 2]).max(), 1e-12)     # bury_grit may only lower the sheet
        for f, slot in zip(m.faces[:len(faces)], m.fmat):
            if m.slots[slot].startswith("Stone_"):
                np.testing.assert_array_equal(np.vstack(m.v)[list(f)], old[list(f)])
        self.assertEqual(m.faces[:len(faces)], faces)
        self.assertEqual({m.slots[k] for k in m.fmat[len(faces):]}, {"Gravel"})

    def test_a_lane_that_is_not_listed_is_left_alone(self):
        m = self.tile()
        with patch.object(streets, "RIM_LANES", ()):
            streets.bed_rim(m, self.city, *TILE, [STONE], None, [])
        self.assertEqual(len(m.faces), len(self.tile().faces))

    def test_a_point_under_a_stone_is_covered_whichever_way_it_is_wound(self):
        p = np.array([[235.3, 379.3], [235.7, 379.3]])
        for stone in (STONE, STONE[::-1]):
            self.assertEqual(streets.covered(p, [stone]).tolist(), [True, False])


if __name__ == "__main__":
    unittest.main()
