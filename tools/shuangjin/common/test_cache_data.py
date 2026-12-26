"""In-memory tests of the cross-process Shuangjin art cache contract."""
from __future__ import annotations

import io
import json
import struct
import unittest
import zlib

import numpy as np

from tools.shuangjin.arch.geo import Fast
from tools.shuangjin.common import cache_data
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.dressing.compose import Item
from tools.shuangjin.dressing.kit import Prop
from tools.shuangjin.nature.geo import Flora


def frame(tree, payload=b""):
    """Build even invalid records with a valid checksum, independently of the writer."""
    meta = json.dumps(tree).encode("utf-8")
    return struct.pack("<4sII", b"SJC\x01", len(meta), zlib.crc32(meta + payload)) + meta + payload


class CacheTests(unittest.TestCase):
    def round_trip(self, original):
        data = cache_data.dumps(original)
        stream = io.BytesIO()
        cache_data.dump(original, stream)
        self.assertEqual(stream.getvalue(), data)
        stream.seek(0)
        restored = cache_data.load(stream)
        self.assertEqual(cache_data.dumps(restored), data)
        return restored

    def test_arrays_and_numeric_scalars_are_exact_and_writable(self):
        inputs = [np.zeros((0, 3)), np.array(-0.0), np.arange(30, dtype=">i4").reshape(5, 6)[::-1, ::2],
                  np.array([[0, 1]], dtype=bool), np.array([np.nan, np.inf], dtype=np.float32),
                  np.float32(.1), np.int64(-6), np.uint64(2**64 - 1), np.bool_(True)]
        for source, restored in zip(inputs, self.round_trip(inputs)):
            self.assertIs(type(restored), type(source))
            self.assertEqual((restored.shape, restored.dtype), (source.shape, source.dtype))
            self.assertEqual(restored.tobytes(), source.tobytes())
            if type(restored) is np.ndarray:
                self.assertTrue(restored.flags.writeable)

    def test_mesh_export_state_and_random_streams_survive(self):
        for cls in (Mesh, Fast, Prop, Flora):
            with self.subTest(cls=cls):
                mesh = cls("SM_Test")
                mesh.box((1, 2, 3), (1, 2, 3), "Timber_Dark")
                mesh.hull_box((1, 2, 3), (1, 2, 3))
                mesh.sockets["Eye"] = ((0., 1., 2.), 90)
                mesh.sway = [(0, np.array([.1, .3]))]
                mesh.rng.gauss(0, 1)
                if cls is Prop:
                    mesh.fn = None
                    mesh.tops = [[1, 2, 3, 4, 5]]
                if cls is Flora:
                    mesh.meta = {"group": "Plants", "at": [0., 1., 2.]}
                    mesh.nrm = [(0, np.array([[.5, 0., .5]]))]
                    mesh.crown, mesh.smooth_deg = np.float64(3), 180
                    mesh.np.integers(10)
                group, copy, kwargs = self.round_trip(("Test", mesh, {"collision": "complex"}))
                self.assertEqual((group, kwargs), ("Test", {"collision": "complex"}))
                self.assertIs(type(copy), cls)
                self.assertEqual(copy.faces, mesh.faces)
                self.assertEqual(copy.sockets, mesh.sockets)
                np.testing.assert_array_equal(np.vstack(copy.fuv), np.vstack(mesh.fuv))
                self.assertEqual(copy.rng.gauss(0, 1), mesh.rng.gauss(0, 1))
                self.assertEqual(copy.rng.random(), mesh.rng.random())
                if cls is Flora:
                    np.testing.assert_array_equal(copy.np.integers(0, 100, 8), mesh.np.integers(0, 100, 8))

    def test_dressing_and_ground_memo(self):
        first = Item("TeaChest", np.float64(1.3), -2.5, .8, 270, tag="屋")
        child = Item("Cup", 1., 2., 3., 0, base=0, kind="on", scale=(1., 2., 1.))
        child.pitch, child.roll = .3, -.2
        key = (2.0, -1.5)
        data = {"rooms": [("counter", "trade", .4, [first, child], [])], key: (1.234, np.int8(2))}
        restored = self.round_trip(data)
        self.assertEqual(list(restored), ["rooms", key])
        self.assertEqual(restored[key], data[key])
        a, b = restored["rooms"][0][3]
        self.assertIs(type(a), Item)
        self.assertFalse(hasattr(a, "pitch"))
        self.assertEqual((b.base, b.pitch, b.roll, b.scale), (0, .3, -.2, (1., 2., 1.)))

    def test_unsupported_types_and_unregistered_attributes_are_rejected(self):
        for value in [np.array([object()], dtype=object), np.zeros(1, dtype=[("x", "i4")]),
                      np.array(["string"]), object(), float("nan")]:
            with self.subTest(value=type(value)), self.assertRaises((TypeError, ValueError)):
                cache_data.dumps(value)
        extra = Mesh("SM_Test")
        extra.unauthorized = True
        with self.assertRaises(ValueError):
            cache_data.dumps(extra)

    def test_damaged_frames_and_unknown_records_are_rejected(self):
        data = cache_data.dumps(np.array([1, 2, 3]))
        for blob in [b"", b"obsolete format", data[:-1], data + b"!", data[:-1] + bytes([data[-1] ^ 1]),
                     frame(["unknown", []]), frame(["dict", [["k", 0], ["k", 1]]]),
                     frame(["item", ["dict", [["__class__", "other"]]]]),
                     frame(["mesh", ["dict", [["name", "incomplete"]]]]),
                     frame(["array", "|O", [1]], b"12345678"), frame(["array", "<f8", [2]], b"12345678"),
                     frame(["array", "<f8", [-1]]), frame(["array", "<i4", [0] * 33]),
                     frame(["array", "<i4", [True]], b"1234"), frame(["scalar", "<i4", [1]], b"1234"),
                     frame(["list", []], b"unused")]:
            with self.subTest(blob=blob[:36]), self.assertRaises(ValueError):
                cache_data.loads(blob)

    def test_nesting_is_bounded(self):
        values = []
        values.append(values)
        with self.assertRaises(ValueError):
            cache_data.dumps(values)
        tree = 1
        for _ in range(70):
            tree = ["tuple", [tree]]
        with self.assertRaises(ValueError):
            cache_data.loads(frame(tree))


if __name__ == "__main__":
    unittest.main()
