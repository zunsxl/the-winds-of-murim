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

    def evaluate(self, p, t, footprint=(.01, .01)):
        env = dict(HLSL, slope=Vec([0., 0.]), P=Vec([*p, 0.]), Phase=t, HeaveCm=3., OpenHeaveCm=12.,
                   cos=fn(np.cos), length=fn(np.linalg.norm), fwidth=lambda _: Vec(footprint))
        run(self.height, env)
        run(self.normal, env)
        return env["h"].z, env["slope"].data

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
