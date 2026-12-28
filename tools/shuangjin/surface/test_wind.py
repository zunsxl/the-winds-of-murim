"""Execute the generated vertex offsets at the joins between a branch and its sprigs."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.nature import atlas
from tools.shuangjin.surface.slots import SLOTS
from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate


def offset_code(builder):
    with patch.object(builder, "Graph") as graph:
        builder.m_leaf()
        calls = graph.return_value.code.call_args_list
        wind = next(c.args[3] for c in calls if c.args[0] == "Wind")
    return translate(wind.split("return o;", 1)[0], False, False)


class FoliageWind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
        builder = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(builder)
        cls.sprig = offset_code(builder)
        cls.bark = translate(builder.WIND, False, False)

    def offset(self, slot, phase, *, v=.246, weight=.84, shelter=0., wind=.85, gust=.55):
        p = SLOTS[slot]["p"]
        args = dict(HLSL, pow=lambda a, b: a ** b, Wind=wind, WindDir=Vec([.866, .50]), Gust=Vec([gust, .30, .12]),
                    Phase=phase, P=Vec([7324., -1501., 1728.]), Weight=weight, Shelter=shelter,
                    Sway=p["SwayCm"], Flutter=p.get("Flutter", 0.), PinRoot=p.get("PinRoot", 0.), Supple=p.get("Supple", 0.),
                    Id=.52, VN=Vec([0., 0., 1.]), UV=Vec([.125, v]))
        run(self.bark if slot == "Bark" else self.sprig, args)
        return args["o"].data

    def test_sprigs_follow_the_bark_while_their_tips_flutter(self):
        for t in (1., 8.7, 19., 51.):
            twig = self.offset("Bark", t)
            for name in ("Leaf_Broad", "Leaf_Maple", "Leaf_Pine", "Leaf_Persimmon"):
                for row in range(4):
                    # The FBX importer flips V. Plants use half precision UVs.
                    _, v0, _, v1 = atlas.cell(row, 0)
                    base = self.offset(name, t, v=float(np.float16(1 - v0)))
                    np.testing.assert_allclose(base, twig, atol=1.e-6)
                    tip = self.offset(name, t, v=float(np.float16(1 - v1)))
                    self.assertGreater(np.linalg.norm(tip - twig), .001)
            # A willow has linked hanging cards. Keep the independent flutter at a join below 2 mm.
            self.assertLess(np.linalg.norm(self.offset("Leaf_Willow", t, v=.004) - twig), .20)

    def test_a_gust_moves_free_tips_and_leaves_roots_and_sheltered_plants_still(self):
        for name, slot in SLOTS.items():
            if slot["master"] != "Leaf":
                continue
            with self.subTest(name=name):
                np.testing.assert_array_equal(self.offset(name, 4., weight=0., v=.004), 0.)
                np.testing.assert_array_equal(self.offset(name, 4., shelter=1., v=.004), 0.)
                wind = [self.offset(name, t, v=.004) for t in range(12)]
                self.assertGreater(np.ptp(np.asarray(wind)[:, 0]), 1.)
                np.testing.assert_allclose(self.offset(name, 0., v=.004), self.offset(name, 120., v=.004), atol=5.e-5)

    def test_grass_stirs_in_a_light_breeze_and_is_not_blown_flat_in_rain(self):
        """The clear-weather wind of 0.25 left every blade as still as the wall behind it."""
        blade = .42                                                          # weight of a 40 cm blade at height 0..1 along it
        t = np.arange(0, 24, 1 / 30)
        def sweep(wind, gust, up=1.):
            return np.array([self.offset("Grass_Blade", s, v=.004, weight=np.sqrt(blade / .70) * up, wind=wind, gust=gust) for s in t])[:, :2]
        noon, rain = sweep(.25, .2), sweep(.85, 1.)
        pace = lambda path: np.percentile(np.linalg.norm(np.diff(path, axis=0), axis=1) * 30, 75)  # noqa: E731
        self.assertGreater(pace(noon), 8.)                                   # centimetres a second at the tip
        self.assertGreater(pace(rain), 1.4 * pace(noon))
        self.assertLess(np.linalg.norm(rain, axis=1).max(), 100 * blade * .62)
        # It bends from the ground: half way up it has gone a quarter of the way.
        half = np.linalg.norm(sweep(.25, .2, .5), axis=1) / np.linalg.norm(noon, axis=1)
        self.assertLess(np.median(half), .30)


if __name__ == "__main__":
    unittest.main()
