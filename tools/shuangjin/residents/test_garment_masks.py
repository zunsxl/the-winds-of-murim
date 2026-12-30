"""Fast garment checks without Git LFS. Run garment_masks --check for the real atlases."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

from tools.shuangjin.residents import garment_masks as masks


class GarmentMasks(unittest.TestCase):
    def test_cast_and_painted_garments(self):
        people = masks.roster()
        self.assertEqual(len(people), 24)
        self.assertNotIn("HuaYan", people.values())
        for number, key in people.items():
            with self.subTest(key=key):
                path = masks.CAST / f"{number:02d}/surface.json"
                parts = json.loads(path.read_text(encoding="utf-8"))["garments"]
                groups = masks.channels(key, parts)
                self.assertEqual(set(groups.values()), {1, 2, 3})
                self.assertFalse(groups.keys() & {"skin", "head", "hair", "cap", "kerchief", "soles", "boots",
                                                  "shoes", "socks", "pouch", "plates", "headband", "headwrap", "gold"})
                for name, channel in (("trousers", 2), ("sash", 3), ("obi", 3)):
                    if name in parts:
                        self.assertEqual(groups[name], channel)
                if number in (9, 11):
                    self.assertFalse(groups.keys() & {"collar", "cuffs"})
                if number == 9:
                    self.assertEqual(groups["facing"], groups["coat"])
                    self.assertEqual(groups["border"], 3)
                    self.assertNotIn("belt", groups)
                if number == 11:
                    self.assertNotIn("facing", groups)
                    self.assertEqual(groups["lining"], 3)
                if number == 15:
                    self.assertFalse(groups.keys() & {"arm_ties", "arm_wraps"})
                    self.assertEqual(groups["collar"], groups["coat"])
                if number == 4:
                    self.assertNotIn("cowl", groups)
                if number == 22:
                    self.assertEqual(groups["collar"], 3)

    def test_same_weave_can_have_three_dyes_and_a_protected_sole(self):
        parts = {name: {"material": "hemp"} for name in ("jacket", "cuffs", "collar", "trousers", "sash", "loops", "soles")}
        groups = masks.channels("Porter", parts)
        names = ["jacket", "trousers", "sash", "soles", "hair", "skin", "head", "buttons"]
        index = np.arange(8).reshape(2, 4).repeat(2, 0).repeat(2, 1)
        rgb, _ = masks.weights(index, names, groups, np.zeros((2, 4), bool))
        np.testing.assert_array_equal(rgb[0, :3], 255 * np.eye(3))
        self.assertFalse(rgb[:, 3].any() or rgb[1].any())
        parts["jacket"]["material"] = "leather"
        with self.assertRaises(ValueError):
            masks.channels("Porter", parts)

    def test_delivered_masks_override_labels_even_at_partial_coverage(self):
        cls = np.zeros((1, 11, 4), np.uint8)
        cls[..., 3] = 1  # empty quilt channel in the source
        cls[0, 0, 0], cls[0, 1, 1], cls[0, 2, 3], cls[0, 3, 0] = 158, 255, 255, 255
        cls[0, 5:, 0] = 255
        cls[0, 5, 2] = 1
        msk = np.zeros((1, 11, 3), np.uint8)
        msk[0, 6:9] = np.eye(3)
        metal = np.zeros((2, 22), np.uint8)
        metal[1, 19] = 1  # only the last of four full-size paint samples
        metal[0, 20] = 255
        np.testing.assert_array_equal(masks.allowed(cls, msk, metal), [[True] * 4 + [False] * 7])

    def test_padding_stops_at_nearer_protected_islands_and_has_a_finite_radius(self):
        index = np.full((2, 22), -1)
        index[0, 6] = 0  # just a corner of a cloth island
        index[:, 12:14] = 1  # skin
        exclude = np.zeros((1, 11), bool)
        exclude[0, 2] = True
        rgb, covered = masks.weights(index, ["coat", "skin"], {"coat": 1}, exclude, padding=2)
        self.assertEqual(np.flatnonzero(covered).tolist(), [3, 6])
        self.assertEqual(np.flatnonzero(rgb[0, :, 0]).tolist(), [1, 3, 4])
        self.assertEqual(rgb[0, 3, 0], 255)

    def test_mixed_seams_and_identity(self):
        names = ["coat", "lining", "trim", "boots"]
        index = np.array([[0, 1, 0, 3, 2, 2], [0, 2, 0, 0, 2, 2]])
        groups = {"coat": 1, "lining": 2, "trim": 3}
        rgb, _ = masks.weights(index, names, groups, np.zeros((1, 3), bool))
        np.testing.assert_array_equal(rgb[0], [[127, 63, 63], [0, 0, 0], [0, 0, 255]])
        weights = rgb / 255.
        base = np.array([[.04, .09, .12], [.4, .25, .09], [.6, .25, .1]])
        np.testing.assert_array_equal(base * (1 + weights[0] @ (np.ones((3, 3)) - 1)), base)
        varied = base * (1 + weights[0] @ (np.eye(3) - 1))
        np.testing.assert_array_equal(varied[1], base[1])
        np.testing.assert_array_equal(varied[2], [0., 0., .1])

    def test_compare_rejects_pixel_drift_and_alpha(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(masks, "SIZE", 2):
            path = Path(folder) / "test.png"
            pixels = np.zeros((2, 2, 3), np.uint8)
            Image.fromarray(pixels).save(path)
            masks.compare(path, pixels)
            pixels[0, 0, 0] = 1
            with self.assertRaises(ValueError):
                masks.compare(path, pixels)
            Image.fromarray(pixels).convert("RGBA").save(path)
            with self.assertRaises(ValueError):
                masks.compare(path, pixels)


if __name__ == "__main__":
    unittest.main()
