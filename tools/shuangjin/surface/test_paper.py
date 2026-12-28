"""Check that the lined shade filters the point behind it, without tinting the room's paper windows."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate


def source():
    spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(module)
    return module.PAPER


def filters():
    lines = source().split("ODay *= .12", 1)[1].split("#if LANTERN_KIND", 1)[1].split("// Render", 1)[0]
    shade, window = lines.split("#else")
    return translate(shade, False, False), translate(window, False, False)


class LinedPaper(unittest.TestCase):
    def test_backlight_at_the_hoops_and_between_them(self):
        shade, window = filters()
        pigment = np.array([.43, .31, .18])
        for code, lantern in ((shade, True), (window, False)):
            response = []
            for light in (0., .2, .6, 1.):
                names = dict(HLSL, c=Vec(pigment), pass_=light)
                run(code, names)
                colour = names["OThrough"].data
                self.assertTrue(np.all(colour >= 0.))
                np.testing.assert_allclose(colour / pigment, colour[0] / pigment[0])
                response.append(colour[0] / pigment[0])
            self.assertEqual(response[0], 0.)
            self.assertTrue(np.all(np.diff(response) > 0.))
            if lantern:
                self.assertLess(response[1], response[2] * .2)
                self.assertLess(response[-1], .025)
            else:
                np.testing.assert_allclose(response, np.array([0., .2, .6, 1.]) * .28)

    def test_a_lit_skin_holds_its_fibres_close_by_and_its_light_in_the_street(self):
        block = source().split("#if LANTERN_KIND")[-1]
        before, card = block.split("#if defined(LUMEN_CARD_CAPTURE)\n")
        self.assertTrue(card.startswith("held = 0.;"))   # what the room receives does not depend on where the eye is
        code = translate(before + card.split("#endif\n", 1)[1].split("#endif")[0], False, False)

        def skin(metres, urban, light, off=0.):
            names = dict(HLSL, c=Vec(np.ones(3)), OThrough=Vec(np.ones(3)), pass_=light, Urban=urban,
                         P=Vec(np.zeros(3)), Cam=Vec(np.array([metres * 100., 0., 0.])), VC=Vec(np.array([0., 0., off, 0.])),
                         distance=lambda a, b: np.linalg.norm(a.data - b.data))
            run(code, names)
            self.assertAlmostEqual(names["OSpec"], .5 * names["c"].data[0])
            return names["c"].data[0]

        self.assertEqual(skin(7., 1., .6), 1.)
        self.assertEqual(skin(.5, 0., .6), 1.)       # by day
        self.assertEqual(skin(.5, 1., .6, 1.), 1.)   # nobody lit it
        self.assertLess(skin(1., 1., .3), .6 * skin(1., 1., .6))
        self.assertLess(skin(1., 1., .6), .1)


if __name__ == "__main__":
    unittest.main()
