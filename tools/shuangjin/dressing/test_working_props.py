"""Construction checks on the actual builders. No cache, placements or Blender required."""
from collections import Counter
import unittest

import numpy as np

from tools.shuangjin.dressing import kit
from tools.shuangjin.dressing.test_water_set_support import parts, span


def boundary(mesh, slot):
    """Open edges by position, including edges on separate material sections."""
    points = [tuple(v) for v in np.vstack(mesh.v)]
    edges = Counter(tuple(sorted((points[a], points[b])))
                    for f, s in zip(mesh.faces, mesh.fmat) if mesh.slots[s] == slot
                    for a, b in zip(f, f[1:] + f[:1]))
    return {edge for edge, n in edges.items() if n == 1}


def mouth(piece):
    p = np.unique(piece.reshape(-1, 3), axis=0)
    return p[np.isclose(p[:, 2], p[:, 2].max()), :2].mean(0)


class WorkingProps(unittest.TestCase):
    def test_the_low_trestle_carries_both_narrow_baskets_and_wide_trays(self):
        m = kit.make("Trestle_Low")
        self.assertFalse(boundary(m, kit.WORN))
        rails = [p for p in parts(m, kit.WORN) if np.ptp(p[:, :, 0]) > .6]
        self.assertEqual(len(rails), 2)
        for prop, yaw in (("Basket_Persimmon", 0), ("Tray_Empty", 0), ("Tray_Persimmon", 0), ("Tray_Tea", 20)):
            with self.subTest(load=prop):
                v = np.vstack(kit.make(prop).v)
                a = np.radians(yaw)
                v[:, :2] = v[:, :2] @ [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
                # Find the low point of the real foot ring over each unchamfered seat.
                for rail in rails:
                    xy = rail[:, :, :2].reshape(-1, 2)
                    here = v[((v[:, :2] > xy.min(0) + .005) & (v[:, :2] < xy.max(0) - .005)).all(1)]
                    self.assertTrue(len(here))
                    x, y, z = here[here[:, 2].argmin()]
                    bearing = span(rail, x, y)[1]
                    self.assertAlmostEqual(z + m.tops[0][-1], bearing, delta=.001)

    def test_no_open_seam_around_the_bucket_at_water_level(self):
        m = kit.make("Bucket")
        height = parts(m, "Water")[0][:, :, 2].mean()
        wood = np.concatenate(parts(m, kit.WORN))
        neighbour = np.roll(wood, 1, axis=1)
        crossed = (wood[:, :, 2] < height) != (neighbour[:, :, 2] < height)
        p, d = wood[crossed], (neighbour - wood)[crossed]
        # Cut every stave at the waterline and check the arcs covered by the resulting segments.
        line = p + d * ((height - p[:, 2]) / d[:, 2])[:, None]
        a, b = np.arctan2(line[:, 1], line[:, 0]).reshape(-1, 2).T
        turn = 2 * np.pi
        width = (b - a + np.pi) % turn - np.pi
        start = a + np.minimum(0, width)
        rays = np.linspace(0, turn, 2048, endpoint=False)
        self.assertTrue((((rays[:, None] - start) % turn) <= np.abs(width) + 1.e-10).any(axis=1).all())

    def test_glaze_meets_the_body_and_inside_wall_without_a_second_skin(self):
        for name, clay, glaze in (("Jar_Water", kit.BROWN, kit.CELADON), ("Vase_Bottle", kit.CELADON, kit.INDIGO)):
            with self.subTest(prop=name):
                m = kit.make(name)
                edge = boundary(m, glaze)
                self.assertTrue(edge)
                self.assertTrue(edge <= boundary(m, clay), "Unmatched glaze edges can expose the underlayer")

    def test_the_three_cloth_stoppers_seat_in_the_necks_of_their_own_bottles(self):
        m = kit.make("Bottles_Shelf")
        bottles = [p for slot in (kit.CELADON, kit.BROWN) for p in parts(m, slot) if p[:, :, 2].min() < .001]
        caps = [p for slot in (kit.FLAX, kit.OCHRE) for p in parts(m, slot) if np.ptp(p[:, :, 0]) > .024
                and np.ptp(p[:, :, 2]) > .016]
        self.assertEqual((len(bottles), len(caps)), (6, 3))
        for cap in caps:
            bottle = min(bottles, key=lambda p: np.linalg.norm(mouth(p) - mouth(cap)))
            np.testing.assert_allclose(mouth(bottle), mouth(cap), atol=.0001)
            rim = bottle[:, :, 2].max()
            self.assertLess(cap[:, :, 2].min(), rim)
            self.assertGreater(cap[:, :, 2].max(), rim)

    def test_the_shop_shelf_rests_on_the_side_and_centre_runners(self):
        m = kit.make("Counter_Shop")
        boards = [p for p in parts(m, kit.WORN) if np.ptp(p[:, :, 0]) > 1.55 and .4 < p[:, :, 2].min() < .44]
        runners = [p for p in parts(m, kit.DARK) if np.ptp(p[:, :, 1]) > .4 and .4 < p[:, :, 2].max() < .44]
        self.assertEqual((len(boards), len(runners)), (3, 4))
        for x in (-.794, -.28, .28, .794):
            runner = min(runners, key=lambda p: abs(p[:, :, 0].mean() - x))
            for board in boards:
                y = board[:, :, 1].mean()
                seat = span(runner, x, y)[1] - span(board, x, y)[0]
                self.assertGreaterEqual(seat, 0)
                self.assertLess(seat, .005)

    def test_the_weighed_packet_lies_on_the_low_pan(self):
        m = kit.make("Counter_Balance")
        low = [p for p in parts(m, kit.BRONZE) if p[:, :, 0].max() < -.1 and np.ptp(p[:, :, 0]) > .15
               and p[:, :, 2].min() < .08]
        paper = max(parts(m, kit.PLAIN), key=lambda p: np.ptp(p[:, :, 2]))
        self.assertEqual(len(low), 2)
        for x in (-.21, -.19):
            for y in (-.006, .006):
                base = span(paper, x, y)[0]
                seat = max(span(p, x, y)[1] for p in low)
                self.assertAlmostEqual(base, seat, delta=.0005)

    def test_the_cart_load_bears_on_both_cleats_across_the_lower_lids(self):
        m = kit.make("Handcart_Loaded")
        wood = parts(m, kit.WORN)
        lids = [p for p in wood if np.ptp(p[:, :, 1]) > .61 and 1.07 < p[:, :, 2].min() < 1.09]
        cleats = [p for p in wood if np.ptp(p[:, :, 0]) > .43 and 1.09 < p[:, :, 2].min() < 1.11]
        feet = [p for p in parts(m, kit.DARK) if np.ptp(p[:, :, 0]) > .43 and 1.12 < p[:, :, 2].min() < 1.13]
        self.assertEqual((len(lids), len(cleats), len(feet)), (6, 2, 2))
        for y in (-.036, .386):
            cleat = min(cleats, key=lambda p: abs(p[:, :, 1].mean() - y))
            foot = min(feet, key=lambda p: abs(p[:, :, 1].mean() - y))
            for x in (-.15, 0, .15):
                lid = min(lids, key=lambda p: np.linalg.norm(p[:, :, :2].mean((0, 1)) - [x, y]))
                bottom, top = span(cleat, x, y)
                self.assertGreaterEqual(span(lid, x, y)[1], bottom)
                self.assertGreaterEqual(top, span(foot, x, y)[0])

    def test_both_bridge_slats_carry_the_top_trap_at_each_side(self):
        m = kit.make("Crab_Pots")
        bamboo = parts(m, kit.BAMBOO)
        slats = [p for p in bamboo if np.ptp(p[:, :, 0]) > .8]
        self.assertEqual(len(slats), 2)
        top = np.concatenate([p for p in bamboo + parts(m, kit.CANE) if .43 <= p[:, :, 2].min() < .44]).reshape(-1, 3)
        for slat in slats:
            for side in (-1, 1):
                y = slat[:, :, 1].mean()
                band = top[(top[:, 0] * side > .1) & (np.abs(top[:, 1] - y) < .013)]
                x, y, z = band[band[:, 2].argmin()]
                seat = span(slat, x, y)[1] - z
                self.assertGreaterEqual(seat, 0.)
                self.assertLess(seat, .005)

    def test_the_heddle_wheels_and_the_bearing_blocks_share_an_axle(self):
        m = kit.make("Loom")
        axles = [p for p in parts(m, kit.PALE) if np.ptp(p[:, :, 0]) > 1.25 and p[:, :, 2].min() > 1.55]
        self.assertEqual(len(axles), 1)
        wood = parts(m, kit.WORN)
        for side in (-1, 1):
            for x in (.4 * side, .62 * side):
                a, b = span(axles[0], x, .21)
                bearings = [span(p, x, .21) for p in wood if abs(p[:, :, 0].mean() - x) < .02
                            and p[:, :, 1].min() < .21 < p[:, :, 1].max() and p[:, :, 2].min() > 1.49]
                self.assertTrue(any(low < a < b < high for low, high in bearings))


if __name__ == "__main__":
    unittest.main()
