"""Checks for the material faults visible on the customs desk, market stalls and window screens."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.surface import sets_craft, test_textures as maps
from tools.shuangjin.surface.slots import SLOTS


class WoodcraftTests(unittest.TestCase):
    def test_sawn_grain_survives_filtering_along_v(self):
        for slot in ("Timber_Dark", "Timber_Worn", "Timber_Pale"):
            with self.subTest(slot=slot):
                y = maps.blocks(maps.luminance(slot), 8)
                self.assertGreater(y.std(), .06 * y.mean())
                self.assertGreater(np.abs(np.diff(y, axis=1)).mean(), 1.8 * np.abs(np.diff(y, axis=0)).mean())

    def test_weathered_board_greys_evenly(self):
        # Orange patches as wide as a hand once repeated along every wall. Fine warm fibres are welcome.
        a = maps.tile("Timber_Worn_D")
        warmth = maps.blocks(a[..., 0] - a[..., 2], 64)
        self.assertLess(warmth.std(), .010)

    def test_worn_board_does_not_light_up_from_behind(self):
        # Tangent-space direction to the lamp from the D3 teller front. Deep checks used to
        # direct the lamp across the back of the panel and turn every fibre gold.
        light = np.array([-135.6, -159.6, -33.2])
        light /= np.linalg.norm(light)
        n = maps.tile("Timber_Worn_N")[::4, ::4] * 2 - 1
        self.assertLess((n @ light > .05).mean(), .01)

    def test_glaze_follows_the_pot_without_broad_daubing(self):
        self.assertLess(maps.blotch("Ceramic_Brown"), .15)
        for slot in ("Ceramic_Brown", "Ceramic_Celadon"):
            with self.subTest(slot=slot):
                # Preserve the round highlight with shallow throwing rings.
                n = maps.tile(slot + "_N")[::4, ::4, :2] * 2 - 1
                self.assertLess(np.percentile(np.linalg.norm(n, axis=2), 95), np.sin(np.radians(7)))

    def test_wicker_spacing_varies_across_the_basket(self):
        y = maps.luminance("Wicker")[::16]
        width = SLOTS["Wicker"]["size"][0]
        # Mean energy across U for bands between 3 and 25 mm, ignoring colour variation over a whole basket.
        spectrum = (np.abs(np.fft.rfft(y, axis=1)) ** 2).mean(axis=0)
        bands = spectrum[int(width / .025):int(width / .003)]
        self.assertLess(bands.max(), .30 * bands.sum())

    def test_oxide_is_rougher_than_the_filed_metal(self):
        for slot in ("Iron", "Bronze"):
            with self.subTest(slot=slot):
                self.assertEqual(SLOTS[slot]["p"]["Metal"], 1)
                rough, metal = maps.tile(slot + "_ORM")[..., 1:].transpose(2, 0, 1)
                self.assertGreater((metal < .35).mean(), .01)
                self.assertGreater((metal > .80).mean(), .10)
                self.assertGreater(rough[metal < .35].mean(), .15 + rough[metal > .80].mean())

    def test_lantern_source_reproduces_staged_transmission(self):
        # A window-only adjustment once reached both lanterns when the whole set was regenerated.
        for slot in ("Paper_Lantern", "Paper_Lantern_Red"):
            with self.subTest(slot=slot), patch.object(sets_craft, "save") as save:
                staged = maps.tile(slot + "_ORM")[..., 2]
                sets_craft.ALL[slot]()
                source = save.call_args.kwargs["metal"]
                self.assertLess(np.abs(staged - source).mean(), 1 / 255)


if __name__ == "__main__":
    unittest.main()
