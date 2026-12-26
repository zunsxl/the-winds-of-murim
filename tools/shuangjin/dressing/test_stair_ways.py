"""Nothing may stand between a stair and the room it serves. The landmarks are built in memory, nothing staged is read.

  python -m unittest tools.shuangjin.dressing.test_stair_ways
"""
import importlib
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.arch.landmarks import doorways, stairways
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.dressing import quick, shells, test_dressing as base, verify
from tools.shuangjin.dressing.compose import Item


def box(x0, y0, x1, y1, top=1.0):
    p = np.array([[x, y, z] for z in (0, top) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float)
    return doorways.triangles([(4, 5, 6, 7), (3, 2, 1, 0), *[(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]], p)


class Lane(unittest.TestCase):
    """A start area 1.8 m wide and 1.2 m deep in front of a stair that climbs north, and the same one turned."""
    START = (0, 0, 1.8, 1.2)

    def lane(self, *boxes, yaw=0):
        tri = np.concatenate([box(5, 5, 6, 6), *boxes])
        if yaw:
            tri = tri[..., [1, 0, 2]]
        start = self.START if not yaw else (0, 0, 1.2, 1.8)
        return stairways.lane(tri, 0, start, yaw)

    def test_measures_the_strip_that_is_free_over_the_whole_depth(self):
        for yaw in (0, 90):
            with self.subTest(yaw=yaw):
                self.assertAlmostEqual(self.lane(yaw=yaw), 1.8, delta=.03)
                self.assertAlmostEqual(self.lane(box(0, .3, .5, .8), yaw=yaw), 1.3, delta=.06)    # beside the way
                self.assertAlmostEqual(self.lane(box(.65, .3, 1.15, .8), yaw=yaw), .65, delta=.06)     # in the middle
                self.assertLess(self.lane(box(0, .1, .9, .4), box(.9, .8, 1.8, 1.1), yaw=yaw), .1)     # two, one behind the other
                self.assertLess(self.lane(box(-.1, .5, 1.9, 1.1), yaw=yaw), .03)
        self.assertAlmostEqual(self.lane(box(.65, .3, 1.15, .8, top=.2)), 1.8, delta=.03)     # low enough to step over


class StairFoot(base.Case):
    """The real landmark, built in memory, with one crate in it. test_dressing.Stairs covers the furnished rooms."""

    def faults(self, name, lot_id, *crates):
        place = importlib.import_module(f"tools.shuangjin.arch.landmarks.{name}").build()
        shell = Mesh(name)
        for part in place.parts.values():
            shell.merge(part)
        # The route survey is slow and has its own tests. Here it finds every stair in order, as it does with this crate.
        rows = [dict(flight=f[:4], foot=9., head=9., at=((0, 0), (0, 0)), ok=True) for f in stairways.TIMBER
                if stairways.LOT[f[0].split("_")[0]][0] == name]
        convert, walls = quick.Tris, quick.Tris(shell)      # once for the building, the crate still goes its own way
        with patch.object(shells, "mesh", return_value=shell), patch.object(stairways, "survey", return_value=rows), \
                patch.object(quick, "Tris", side_effect=lambda mesh: walls if mesh is shell else convert(mesh)):
            return [verify.stair_ways(lot_id, [(lot_id, [Item("Crate", *at)] if at else [], None)]) for at in ((), *crates)]

    def caught(self, name, lot_id, end, *at):
        empty, found = self.faults(name, lot_id, at)
        self.assertEqual(empty, [])
        self.assertEqual(len(found), 1, found)      # that place and no other
        self.assertIn(f"free across the {end}", found[0])

    def test_one_crate_at_the_customs_foot(self):
        self.caught("customs", "D3-01", "foot", -12.64, -2.95, 0, 0)      # east, south, height, heading in the lot

    def test_one_crate_at_the_upper_teahouse_foot(self):
        """No other rule sees this one, and the layout tool only keeps clear of it by its own choice."""
        self.caught("teahouse", "D4-01", "foot", -5.8, -5.2, 4.4, 0)


if __name__ == "__main__":
    unittest.main()
