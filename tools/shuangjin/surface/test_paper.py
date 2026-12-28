"""Check that the lined shade filters the point behind it, without tinting the room's paper windows."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate


def filters():
    spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(module)
    lines = module.PAPER.split("ODay *= .12", 1)[1].split("#if LANTERN_KIND", 1)[1].split("// Render", 1)[0]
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


if __name__ == "__main__":
    unittest.main()
