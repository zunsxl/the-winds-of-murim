"""Look at the generated tiles for the faults an art review found: scallops on timber, blotches, a chopped straw weave.

Run after build_textures.py. A tile that has not been built is skipped.
"""
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
ROOT in map(Path, sys.path) or sys.path.insert(0, str(ROOT))
from tools.shuangjin.surface.slots import SLOTS                            # noqa: E402

STAGED = ROOT/"Staging/Crossings/Textures"


def tile(name):
    path = STAGED/f"T_{name}.png"
    if not path.is_file():
        raise unittest.SkipTest(f"{path.name} is not built")
    return np.asarray(Image.open(path).convert("RGB"), float)/255


def luminance(slot):
    a = tile(slot + "_D")
    return np.where(a <= .04045, a/12.92, ((a + .055)/1.055)**2.4) @ (.2126, .7152, .0722)


def blocks(a, k):
    h, w = a.shape[0]//k*k, a.shape[1]//k*k
    return a[:h, :w].reshape(h//k, k, w//k, k).mean((1, 3))


def blotch(slot):
    """Contrast that is left once detail under about 16 pixels is averaged away, as a share of the mean."""
    b = blocks(luminance(slot), 16)
    return b.std()/b.mean()


class TextureTests(unittest.TestCase):
    def test_dark_timber_has_no_scallops_across_the_grain(self):
        slope = blocks(tile("Timber_Dark_N")[..., 1]*2 - 1, 8)             # grain runs along V, so a tool scoop tilts green
        self.assertLess(np.degrees(np.arctan(np.abs(slope))).mean(), .8)

    def test_dark_timber_keeps_enough_colour_to_read_in_shade(self):
        self.assertGreater(luminance("Timber_Dark").mean(), .035)
        self.assertLess(luminance("Timber_Dark").mean(), .060)

    def test_quiet_surfaces_have_no_blotches(self):
        for slot, most in {"Ceramic_Celadon": .05, "Straw": .13, "Stone_Paver": .058}.items():
            with self.subTest(slot=slot):
                self.assertLess(blotch(slot), most)

    def test_straw_runs_along_v_so_a_loose_stalk_is_not_chopped(self):
        y = luminance("Straw")
        self.assertGreater(np.abs(np.diff(y, axis=1)).mean(), 2.5*np.abs(np.diff(y, axis=0)).mean())

    def test_floor_scuffs_are_sparse_and_never_read_as_metal(self):
        for slot in ("Stone_Paver", "Stone_Step", "Stone_Pale"):
            with self.subTest(slot=slot):
                self.assertEqual(SLOTS[slot]["p"]["Metal"], 0)
                blue = tile(slot + "_ORM")[..., 2]
                self.assertGreater(blue.max(), .5)
                self.assertTrue(.005 < blue.mean() < .10, blue.mean())


if __name__ == "__main__":
    unittest.main()
