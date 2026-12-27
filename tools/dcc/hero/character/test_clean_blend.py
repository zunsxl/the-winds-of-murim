"""Local paths leave a .blend file and nothing else moves. Needs no Blender and no art files."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clean_blend  # noqa: E402

# Put together here, so that this file does not hold a personal path itself.
HOME = b"C:" + b"\\" + b"Users" + b"\\" + b"Somebody" + b"\\"


class Paths(unittest.TestCase):
    def test_only_the_path_changes_and_the_length_stays(self):
        data = b"mesh\0\x01" + HOME + b"work\\T_a_D.png\0" + b"\0" * 9 + b"end"
        after, names = clean_blend.neutral(data)
        self.assertEqual(names, ["//T_a_D.png"])
        self.assertEqual(len(after), len(data))
        self.assertTrue(after.startswith(b"mesh\0\x01//T_a_D.png\0") and after.endswith(b"end"))
        self.assertEqual(clean_blend.left_over(after), [])

    def test_a_folder_leaves_no_name_behind(self):
        self.assertEqual(clean_blend.neutral(HOME + b"Documents\0")[1], ["//"])

    def test_the_project_folder_goes_wherever_it_lies(self):
        data = str(clean_blend.ROOT).encode() + b"\\ArtSource\\rig.blend\0"
        self.assertEqual(clean_blend.neutral(data)[1], ["//rig.blend"])

    def test_wide_text_is_seen(self):
        self.assertTrue(clean_blend.left_over(HOME.decode().encode("utf-16-le")))

    def test_neutral_paths_stay(self):
        data = b"//..\\Textures\\T_a_D.png\0/tmp\\\0"
        self.assertEqual(clean_blend.neutral(data), (data, []))


if __name__ == "__main__":
    unittest.main()
