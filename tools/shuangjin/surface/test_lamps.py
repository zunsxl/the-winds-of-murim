"""Check that a surface beside a street lantern finds its lamp, and that only there its light is held back."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from tools.shuangjin.surface import lamps
from tools.shuangjin.surface.slots import SLOTS
from tools.shuangjin.surface.tex import OUT


class Lamps(unittest.TestCase):
    def test_everything_within_reach_finds_its_lamp(self):
        points = np.array(lamps.street_lamps())
        tab = lamps.table(points)
        rng = np.random.default_rng(5)
        for p in points:
            for _ in range(24):
                way = rng.normal(size=3)
                q = p + way / np.linalg.norm(way) * rng.uniform(0, lamps.REACH)
                true = min(np.linalg.norm(points - q, axis=1))
                self.assertLess(abs(np.linalg.norm(lamps.find(tab, q) - q) - true), 2.5)

    def test_a_street_without_a_lamp_reads_far_away(self):
        tab = lamps.table([(100., 200., 900.)])
        self.assertGreater(np.linalg.norm(lamps.find(tab, (900., 200., 900.)) - (900., 200., 900.)), 1000)

    def test_the_staged_map_matches_the_light_table(self):
        np.testing.assert_array_equal(np.asarray(Image.open(OUT / "T_SJ_Lamps.png")), lamps.table(lamps.street_lamps()))

    def test_no_slot_reaches_past_the_map(self):
        reach = {k: r["p"]["LampReach"] for k, r in SLOTS.items() if r["p"]["LampReach"]}
        self.assertLessEqual(max(reach.values()), lamps.REACH)
        self.assertFalse([k for k in reach if SLOTS[k]["master"] not in ("Surface", "Cloth", "Bark")])

    def test_a_hold_only_beside_a_lit_lamp(self):
        from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate
        spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(module)
        line = module.LAMPLIT.split("float gap = ")[1].split("float faint")[0]
        code = translate("float gap = " + line, False, False)

        def share(cm, urban, albedo=.4):
            names = dict(HLSL, C=Vec(np.full(3, albedo)), P=Vec(np.zeros(3)), lamp=Vec(np.array([cm, 0., 0.])), Reach=100., Urban=urban,
                         distance=lambda a, b: np.linalg.norm(a.data - b.data))
            run(code, names)
            return names["C"].data[0] / albedo

        self.assertAlmostEqual(share(50., 1.), .25)
        self.assertAlmostEqual(share(50., .508), .25)              # a rainy dusk burns the lamps at half weight
        self.assertEqual(share(120., 1.), 1.)
        self.assertEqual(share(20., 0.), 1.)                       # by day
        for albedo in (.04, .25):                                  # wood and bamboo keep a few steps of the 8-bit colour buffer
            self.assertGreater(share(4., 1., albedo) * albedo * 255 * 12.92, 5)


if __name__ == "__main__":
    unittest.main()
