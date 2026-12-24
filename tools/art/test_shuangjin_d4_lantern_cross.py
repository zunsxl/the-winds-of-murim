"""Read the four shop approaches from the installed street and canopy."""

import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("art", "dcc", "ue_import")]
import assemble_shuangjin as assembly
import shuangjin_common as sj
from build_shuangjin_scenes import terrain
from test_shuangjin_d4_approach import placed
from test_shuangjin_sites import catalog, feet, landscape, placements, surface, world


class LanternCross(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.district = placements(4)
        cls.street = placed(cls.district["Street_D4"])
        cls.lots = {p["id"]: p for p in sj.load_layout()["Lots"]}
        cls.height = terrain()
        cls.canopy = placed(cls.district["CONN_D4_110"])

    def check_walk(self, key, length):
        # Start with the actual front of the shop. Don't infer the way to
        # the street from the paving schedule or the height of the stairs.
        origin = self.district[key]
        front = self.lots[key]["footprintCm"][0][1]
        distances = np.arange(1., length+1, 4)
        offset = np.zeros(len(distances))
        if key == "BLD_D4_054":
            offset = np.interp(distances, [78, 272, 415, 540], [0, -51, -51, -40])
        u, d = np.meshgrid(np.arange(-100, 101, 10), distances)
        points = world(np.column_stack(((u+offset[:, None]).ravel(), front-d.ravel(),
                                        np.zeros(d.size))), origin)
        self.check_paving(key, points, d.shape)

        # At the canopy the near pier stands opposite the left pier at
        # the far curb. Check the turning strip in sill space, including
        # vertical faces which a downward ray could miss.
        local = np.asarray(origin["locationCm"])
        a = math.radians(origin["yawDeg"])
        inverse = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        fit = [placed(origin), placed(self.district[key+"_Front"]), self.canopy, self.street]
        for part in fit:
            for kind, faces in part.items():
                span = ((faces[:, :, 2].max(axis=1) > local[2]+45) &
                        (faces[:, :, 2].min(axis=1) < local[2]+279))
                xy = (faces[span, :, :2] - local[:2]) @ inverse
                depth = front-xy[:, :, 1]
                near, far = depth.min(axis=1), depth.max(axis=1)
                lo = np.interp(near, distances, offset)
                hi = np.interp(far, distances, offset)
                left = np.minimum(lo, hi)
                right = np.maximum(lo, hi)
                left[(near < 415) & (far > 272)] = offset.min()
                obstacle = ((near < length) & (far > -12) &
                            (xy[:, :, 0].min(axis=1) < right+100) &
                            (xy[:, :, 0].max(axis=1) > left-100))
                self.assertFalse(obstacle.any(), (key, kind, xy[obstacle][:1]))

    def check_paving(self, key, points, shape):
        ground = landscape(self.height, points).max(axis=0)
        floors = []
        for kind, road in self.street.items():
            bed = surface(road, points, 98)
            self.assertTrue(np.isfinite(bed).all(), (key, kind, "break in the bed"))
            self.assertGreater(float((bed-ground).min()), 0, (key, kind, "terrain above flags"))
            z = bed.reshape(shape)
            for axis in (0, 1):
                self.assertLessEqual(np.abs(np.diff(z, axis=axis)).max(), 18, (key, kind))
            floors.append(z)

        # The steps down the cross street run sideways through both
        # paths. Adjacent road boxes overlap by 2 cm at the riser. At
        # every discrepant sample, require a matching plane on BOTH
        # representations within that distance, including at the skew.
        visible, solid = floors
        different = np.abs(visible-solid) > 2.1
        if different.any():
            nearby = points[different.ravel(), None, :] + np.array([
                (2.1, 0, 0), (-2.1, 0, 0), (0, 2.1, 0), (0, -2.1, 0)])
            for kind, top in (("visible", solid), ("collision", visible)):
                samples = surface(self.street[kind], nearby.reshape(-1, 3), 98)
                mismatch = abs(samples.reshape(-1, 4)-top[different, None])
                self.assertLessEqual(mismatch.min(axis=1).max(), 2.1, (key, kind))

    def check_flank(self, key, across, out):
        x, y = np.meshgrid(across, out)
        front = self.lots[key]["footprintCm"][0][1]
        points = world(np.column_stack((x.ravel(), front-y.ravel(), np.zeros(x.size))),
                       self.district[key])
        self.check_paving(key, points, x.shape)

    def test_carriers_side_stair(self):
        self.check_flank("BLD_D4_054", range(-310, -111, 3), range(112, 273, 5))

    def test_both_sides_of_the_ridge_landing(self):
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                self.check_flank("BLD_D4_056", sign*np.arange(100, 237, 3), range(201, 362, 5))

    def test_sweets_to_almond_counter(self):
        self.check_flank("BLD_D4_053", range(-540, -89, 5), range(1283, 1611, 4))
        # Walk the complete 232 by 220 cm work lane on the stall axis.
        x, y = np.meshgrid(range(11964, 12197, 4), range(-11899, -11678, 4))
        points = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 860.)))
        self.check_paving("STL_D4_044", points, x.shape)
        # The turned header must not raise the installed pitch.
        for article in ("STL_D4_044_Item_0", "STL_D4_044_Item_6"):
            rim = feet(self.district[article])
            for road in self.street.values():
                np.testing.assert_allclose(surface(road, rim, 50), 860, atol=.01, rtol=0)

    def test_recessed_sill(self):
        self.check_walk("BLD_D4_040", 330)

    def test_sweet_shop_crest(self):
        self.check_walk("BLD_D4_053", 1750)

    def test_lantern_maker_to_canopy(self):
        self.check_walk("BLD_D4_054", 540)

    def test_noodle_shop_landing(self):
        self.check_walk("BLD_D4_056", 524)

    def test_ridge_stay_clears_tiles_and_reaches_finial(self):
        arc = "LNK_D4_TeahouseRidgeLane_Arc_0_3"
        end = arc+"_Left"
        shop = self.district["BLD_D4_056"]
        ties = assembly.garland_ties(sj.load_layout(), self.district, catalog(),
                                     self.height*1.28+32768)
        tie = next(t for t in ties if t["id"] == end)
        self.assertIsNone(tie["foot"])
        np.testing.assert_allclose(tie["end"], [13619.242, -10277.983, 1450], atol=.01, rtol=0)
        self.assertLess(math.dist(tie["end"], tie["anchor"]), 675)
        points = np.linspace(tie["end"], tie["anchor"], 501)
        z = surface(placed(shop)["visible"], points, 550)
        clearance = points[:, 2]-z
        # Including the cord radius, all but the last three centimetres
        # of the stay must pass above the tiles. The end seats in the neck.
        self.assertGreater(clearance[:-3].min(), 1.38)
        self.assertTrue(-5 < clearance[-1] < -2)
