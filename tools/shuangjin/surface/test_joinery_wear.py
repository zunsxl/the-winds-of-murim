"""Read the response of the worked edge from the actual material graph."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.surface.slots import SLOTS
from tools.shuangjin.surface.test_plaster import shader
from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate


class WorkedEdge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
        cls.materials = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(cls.materials)
        code = shader(cls.materials, "Surface")
        start = code.index("float bare =")
        cls.fibres = translate(code[start:code.index("#endif", start)], False, False)

    def wood(self, slot="Timber_Worn", normal_z=.51, film=.003, rub=1., height=.56):
        values = dict(HLSL, FreshGrain=SLOTS[slot]["p"].get("FreshGrain", 0), Ng=Vec([0., 0., normal_z]),
                      wear=rub, VC=Vec([film, rub, 0., 1.]), H=height, alb=Vec([.14, .088, .054]))
        run(self.fibres, values)
        return values["alb"].data

    def test_no_bleaching_on_broad_faces_or_dark_ends(self):
        self.assertEqual([k for k, r in SLOTS.items() if r["p"].get("FreshGrain")], ["Timber_Worn"])
        for case in (dict(slot="Timber_Dark"), dict(slot="Stone_Rubble"), dict(rub=.87),
                     dict(normal_z=1.), dict(normal_z=-1.), dict(film=.20)):
            np.testing.assert_allclose(self.wood(**case), [.14, .088, .054], rtol=0, atol=1.e-9)

    def test_loaded_crest_preserves_the_grain(self):
        clean = self.wood()
        self.assertTrue(np.all(clean > self.wood(rub=.95)))
        self.assertTrue(np.all(self.wood(rub=.95) > self.wood(rub=.85)))
        self.assertTrue(np.all(self.wood(height=.8) > self.wood(height=.3)))
        self.assertTrue(np.all(clean < [.52, .42, .33]))

    def test_surface_only(self):
        for key in ("Surface", "Plaster", "Ground", "Blend", "Bark", "Cloth"):
            code = shader(self.materials, key)
            self.assertIn(f"#define SJ_JOINERY {int(key == 'Surface')}", code)


if __name__ == "__main__":
    unittest.main()
