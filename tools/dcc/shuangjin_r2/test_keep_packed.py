"""Check that only the chosen texels of a fresh bake replace the delivered paint.

    python -B tools/dcc/shuangjin_r2/test_keep_packed.py
"""
import unittest

import numpy as np
from PIL import Image

import keep_packed


class KeepPacked(unittest.TestCase):
    def setUp(self):
        self.old = Image.fromarray(np.full((4, 4, 3), 10, 'u1'))
        self.new = Image.fromarray(np.full((4, 4, 3), 200, 'u1'))

    def test_only_the_chosen_texels_change(self):
        fresh = np.zeros((4, 4), bool)
        fresh[1, 2] = True
        out = keep_packed.merged(self.old, self.new, fresh)
        self.assertEqual(out[1, 2].tolist(), [200] * 3)
        self.assertEqual(int((out == 200).any(-1).sum()), 1)

    def test_a_smaller_mask_covers_whole_blocks(self):
        fresh = np.array([[True, False], [False, False]])
        out = keep_packed.merged(self.old, self.new, fresh)
        self.assertTrue((out[:2, :2] == 200).all())
        self.assertEqual(int((out == 200).any(-1).sum()), 4)

    def test_maps_of_another_size_stop_the_run(self):
        with self.assertRaises(ValueError):
            keep_packed.merged(self.old, self.new.resize((2, 2)), np.zeros((4, 4), bool))

    def test_nothing_new_without_a_height(self):
        self.assertFalse(keep_packed.chosen(9).any())


if __name__ == '__main__':
    unittest.main()
