"""Made-up files for check_names.py. No Blender, no model. It takes a moment.

    python -B tools/dcc/shuangjin_r2/test_check_names.py
"""
import json
from pathlib import Path
import struct
import tempfile
import unittest

import check_names

PLACE, CHANCE = b'D:\\made up\\folder\\file.blend', b'o:\\zof\\zoN\\'


def node(name, values, below=b'', at=27):
    body = b''.join(values)
    size = 13 + len(name) + len(body) + len(below)
    return struct.pack('<IIIB', at + size, len(values), len(body), len(name)) + name + body + below


def text(b):
    return b'S' + struct.pack('<I', len(b)) + b


def array(kind, b, packed=1, many=1):
    return kind + struct.pack('<III', many, packed, len(b)) + b


def fbx(*values, tail=b''):
    return check_names.FBX + struct.pack('<I', 7400) + node(b'Vertices', values) + b'\0' * 13 + tail


class Names(unittest.TestCase):
    def count(self, raw, user='nobody here'):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'x'
            path.write_bytes(raw)
            return check_names.private(path, user)

    def test_packed_numbers_are_left_out(self):
        for kind in (b'f', b'd', b'l', b'i'):
            self.assertEqual(self.count(fbx(array(kind, CHANCE))), 0)

    def test_every_other_place_counts(self):
        self.assertEqual(self.count(fbx(text(PLACE))), 1)
        self.assertEqual(self.count(fbx(b'R' + struct.pack('<I', len(PLACE)) + PLACE)), 1)
        self.assertEqual(self.count(fbx(array(b'c', PLACE))), 1)
        self.assertEqual(self.count(fbx(array(b'i', PLACE + b'\0' * (-len(PLACE) % 4), 0, -(-len(PLACE) // 4)))), 1)
        self.assertEqual(self.count(fbx(array(b'd', CHANCE), tail=PLACE)), 1)
        self.assertEqual(self.count(fbx(array(b'd', CHANCE), text(PLACE))), 1)

    def test_entry_below_an_entry(self):
        below = node(b'Path', [text(PLACE)], at=27 + 13 + 4) + b'\0' * 13
        raw = check_names.FBX + struct.pack('<I', 7400) + node(b'Rest', [], below) + b'\0' * 13
        self.assertEqual(check_names.numbers_fbx(raw), [])
        self.assertEqual(self.count(raw), 1)

    def test_broken_file_is_searched_whole(self):
        raw = fbx(array(b'd', PLACE))
        self.assertEqual(self.count(raw), 0)
        self.assertEqual(self.count(raw[:27] + b'\xff\xff\xff\x7f' + raw[31:]), 1)
        self.assertEqual(self.count(raw[:-13]), 1)

    def test_user_counts_even_between_numbers(self):
        self.assertEqual(self.count(fbx(array(b'd', b'..somebody..')), 'somebody'), 1)

    def test_glb_and_plain_files(self):
        doc = json.dumps({'accessors': [{'bufferView': 0}], 'bufferViews': [{'byteLength': len(PLACE)}]}).encode()
        raw = b'glTF' + b'\0' * 8 + struct.pack('<I', len(doc)) + b'JSON' + doc + b'\0' * 8 + PLACE
        self.assertEqual(self.count(raw), 0)
        self.assertEqual(self.count(raw + PLACE), 1)
        self.assertEqual(self.count(PLACE), 1)


if __name__ == '__main__':
    unittest.main()
