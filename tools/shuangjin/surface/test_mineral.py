"""Offline checks for the inherited Shuangjin material channels and the physical scale of wear."""
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.surface import sets_ground, sets_mineral  # noqa: E402
from tools.shuangjin.surface.tex import OUT, Tile  # noqa: E402


def channel(slot, map_name, component):
    path = OUT / f"T_{slot}_{map_name}.png"
    if not path.is_file():
        raise unittest.SkipTest(f"{path.name} is not built")
    with Image.open(path) as image:
        return image.getchannel(component)


class MineralTests(unittest.TestCase):
    def test_high_grains_keep_their_polish_after_filtering(self):
        # Average height and roughness independently. Premultiplication would weight the channels by height. Measure
        # height from its surroundings, because the sole polishes the grain and not the high side of a slab.
        for slot in ("Stone_Paver", "Stone_Step", "Stone_Pale"):
            with self.subTest(slot=slot):
                h = channel(slot, "D", "A")
                broad = h.reduce(32).resize((h.width // 4, h.height // 4), Image.BICUBIC)
                h = np.asarray(h.reduce(4), float) - np.asarray(broad, float)
                rough = np.asarray(channel(slot, "ORM", "G").reduce(4), float)
                low, high = np.quantile(h, (.25, .75))
                self.assertLess(rough[h >= high].mean(), rough[h <= low].mean() - 4)

    def test_polish_does_not_lie_in_clouds(self):
        # Patches of polish a hand wide show in low sun as pale smudges on every step and paver.
        for slot, metres in (("Stone_Paver", 2.0), ("Stone_Step", 1.6), ("Stone_Pale", 1.4)):
            with self.subTest(slot=slot):
                rough = channel(slot, "ORM", "G")
                cells = round(metres / .06)
                broad = np.asarray(rough.resize((cells, cells), Image.BOX), float)
                self.assertLess(broad.std(), 2.5)

    def test_dressed_stone_and_trodden_earth_have_no_grain(self):
        # Torn, slate-like relief once ran the same way through every slab. Compare slopes a centimetre wide along both axes.
        for slot in ("Stone_Paver", "Stone_Step", "Stone_Pale", "Earth"):
            with self.subTest(slot=slot):
                n = [np.asarray(channel(slot, "N", c).resize((256, 256), Image.BOX), float).ravel() for c in "RG"]
                low, high = np.linalg.eigvalsh(np.cov(n))
                self.assertLess(high / low, 1.5)

    def test_plaster_loss_tracks_the_fraction_requested_by_the_shader(self):
        # The shader compares ORM blue against a loss threshold only on worn and dirty parts of the wall.
        for slot in ("Plaster_Lime", "Plaster_Damp"):
            with self.subTest(slot=slot):
                order = np.asarray(channel(slot, "ORM", "B"))
                for loss in (.04, .15, .35):
                    self.assertAlmostEqual((order < loss * 255).mean(), loss, delta=.012)
                # Early failures cluster into small chips. Independent speckles sparkle in a moving view.
                missing = order < 25
                self.assertGreater((missing & np.roll(missing, 4, axis=0)).sum(), .5 * missing.sum())

    def test_chisel_direction_survives_at_a_centimetre_pitch(self):
        for angle, across in ((0, 0), (np.pi / 2, 1)):
            with self.subTest(angle=angle):
                tile = Tile("Chisel", 256, (.32, .32))
                h = sets_mineral.tooling(tile, .010, .0015, angle=angle, spread=.06)
                self.assertGreaterEqual(h.min(), -.00151)
                self.assertLessEqual(h.max(), 0)
                slope = [np.abs(np.diff(h, axis=k)).mean() for k in range(2)]
                self.assertGreater(slope[across], 2 * slope[1 - across])

    def test_grit_settles_in_silt_and_never_stacks_on_itself(self):
        layers = ((.041, .65, .011), (.013, .85, .005))

        def settle(silt, substrate=0., layers=layers):
            tile = Tile("Bed", 128, (.25, .25))
            bed = np.zeros_like(tile.u)
            soil = np.full((*bed.shape, 3), .1, np.float32)
            return sets_ground.aggregate(tile, soil, bed + substrate, bed, silt, layers)

        _, clean, exposed = settle(0.)
        _, filled, visible = settle(1.)
        self.assertGreater(exposed.mean(), visible.mean())
        self.assertTrue(np.all(filled <= clean))
        c, high, covered = settle(0., .03)
        np.testing.assert_allclose(c, .1)
        np.testing.assert_allclose(high, .03)
        self.assertFalse(covered.any())

        # An empty cell has no stone to fill a depression below the bed.
        c, low, covered = settle(0., -.002, ((.02, 0., .005),))
        np.testing.assert_allclose(c, .1)
        np.testing.assert_allclose(low, -.002)
        self.assertFalse(covered.any())


if __name__ == "__main__":
    unittest.main()
