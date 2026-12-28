"""Check the normals against the displaced water surface in native world centimetres."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.surface.test_rain import HLSL, Vec, fn, run, translate


class Estuary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
        m = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(m)
        cls.height = translate(m.HEAVE.replace("return ", "h = "), False, False)
        start = m.WATER.index("float2 turns =")
        cls.normal = translate(m.WATER[start:m.WATER.index("float bed =", start)], False, False)
        start = m.WATER.index("OSpec = .255;")
        cls.strokes = translate(m.WATER[start:m.WATER.index("[branch] if (Gust.w", start)], False, False)

    def evaluate(self, p, t, footprint=(.01, .01)):
        env = dict(HLSL, slope=Vec([0., 0.]), P=Vec([*p, 0.]), Phase=t, HeaveCm=3., OpenHeaveCm=12.,
                   cos=fn(np.cos), length=fn(np.linalg.norm), fwidth=lambda _: Vec(footprint))
        run(self.height, env)
        run(self.normal, env)
        return env["h"].z, env["slope"].data

    def test_far_water_shows_broken_light_and_near_water_is_unchanged(self):
        def spec(height, x, lean, breeze=.5, dist=20000.):
            names = dict(HLSL, turns=Vec([x, .3*x]), resolved=Vec([1., 1.]), b=Vec([lean, 0.]), s=Vec([0., 0.]), paw=.5,
                         breeze=breeze, dist=dist, V=Vec([(1. - height**2)**.5, 0., height]))
            run(self.strokes, names)
            return names["OSpec"]

        spread = [spec(.06, x, lean) for x in np.linspace(0., 1., 41) for lean in (-.1, 0., .1)]
        self.assertGreater(max(spread), .22)
        self.assertLess(min(spread), .14)
        self.assertGreaterEqual(min(spread), .255*.06 - 1e-9)              # it never turns black
        for x in (0., .25, .75):
            self.assertAlmostEqual(spec(.35, x, 0.), .255)                 # from a boat or a quay edge
            self.assertAlmostEqual(spec(1., x, 0.), .255)
            self.assertGreater(spec(.06, x, 0., dist=5000.), .255*.45 - 1e-9)
        self.assertGreater(min(spec(.06, x, 0., breeze=0.) for x in np.linspace(0., 1., 41)), min(spread))

    def test_match_crest_on_each_side_of_amplitude_blend(self):
        # The near sheet and the open estuary have different amplitudes.
        # Compare the slopes at fixed amplitude on both sides of the transition.
        for p in ([80., -5650.], [-67886., 5106.]):
            for t in (0., .4, 2.32, 15., 80.):
                z, slope = self.evaluate(p, t)
                eps = .2
                dz = [(self.evaluate(p - e, t)[0] - self.evaluate(p + e, t)[0])/(2*eps) for e in eps*np.eye(2)]
                np.testing.assert_allclose(slope, dz, atol=1.e-7)
                self.assertLessEqual(abs(z), 12.)

    def test_subpixel_wave_trains_fade_independently_and_repeat_without_a_jump(self):
        for p in ([80., -5650.], [35000., 0.], [-67886., 5106.]):
            z, full = self.evaluate(p, 0.)
            self.assertGreater(np.linalg.norm(full), .0001)
            end, repeat = self.evaluate(p, 120.)
            self.assertAlmostEqual(z, end, places=4)
            np.testing.assert_allclose(full, repeat, atol=1.e-6)
            np.testing.assert_array_equal(self.evaluate(p, 0., (.7, .7))[1], [0., 0.])
            a, b = [self.evaluate(p, 0., widths)[1] for widths in ((.01, .7), (.7, .01))]
            np.testing.assert_allclose(a + b, full, atol=1.e-9)


if __name__ == "__main__":
    unittest.main()
