"""Exercise the normal layers in Blender's resident FBX output without starting Blender."""
from array import array
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

import lod_normals


POINTS = np.array([[.1, .1, 0.], [1., .1, 0.], [.1, 1., 0.]])
# FBX stores the complement of the last index of each polygon.
PAIR = np.array([0, 1, ~2, 0, 2, ~1], 'i')
POINT, CORNER = b'ByVertice', b'ByPolygonVertex'


def node(name, *props, children=()):
    return SimpleNamespace(id=name, props=list(props), elems=list(children))


def fixture():
    layer = node(b'LayerElementNormal', children=[
        node(b'MappingInformationType', POINT), node(b'ReferenceInformationType', b'IndexToDirect'),
        node(b'Normals', array('d', [0., 0., 0., .6, -.8, 0., 0., -1., -0.])),
        node(b'NormalsIndex', array('i', [0, 1, 2]))])
    mesh = node(b'Geometry', 42, b'Body', b'Mesh', children=[
        node(b'Vertices', array('d', POINTS.ravel())), node(b'PolygonVertexIndex', array('i', PAIR)), layer])
    shape = node(b'Geometry', 43, b'Blink', b'Shape', children=[node(b'Normals', array('d', [0., 0., 0.]))])
    return node(b'', children=[node(b'Objects', children=[mesh, shape])]), layer, shape


class ReducedNormals(unittest.TestCase):
    def test_back_to_back_faces_split_a_single_zero(self):
        fixed, ids, count = lod_normals.corrected(POINTS, PAIR, CORNER, np.zeros((1, 3)), np.zeros(6, 'i'))
        self.assertEqual(count, 6)
        np.testing.assert_array_equal(fixed[ids], [[0., 0., 1.]] * 3 + [[0., 0., -1.]] * 3)
        self.assertIsNone(lod_normals.corrected(POINTS, PAIR, CORNER, fixed, ids))

    def test_split_only_the_cancelled_point_and_preserve_shape_deltas(self):
        root, layer, shape = fixture()
        mapping, _, vectors, indices = layer.elems
        old = np.array(vectors.props[0]).reshape(-1, 3)
        delta = shape.elems[0].props[0]
        self.assertEqual(lod_normals.repair_layers(root), 2)
        self.assertEqual(mapping.props, [CORNER])
        fixed, ids = np.array(vectors.props[0]).reshape(-1, 3), np.array(indices.props[0])
        np.testing.assert_array_equal(fixed[ids[[0, 3]]], [[0, 0, 1], [0, 0, -1]])
        np.testing.assert_array_equal(ids[[1, 2, 4, 5]], [1, 2, 2, 1])
        self.assertEqual(fixed[1:3].tobytes(), old[1:].tobytes())
        self.assertIs(shape.elems[0].props[0], delta)
        self.assertEqual(lod_normals.repair_layers(root), 0)

    def test_nonunit_and_nonfinite_corners_use_their_own_face(self):
        vectors = np.array([[0., -.02, 0.], [np.nan, 0., 1.], [.6, .800001, -0.]])
        index = np.array([2, 0, 2, 2, 1, 2], 'i')
        fixed, ids, count = lod_normals.corrected(POINTS, PAIR, CORNER, vectors, index)
        self.assertEqual(count, 2)
        np.testing.assert_array_equal(fixed[ids[[1, 4]]], [[0, 0, 1], [0, 0, -1]])
        self.assertEqual(fixed[2].tobytes(), vectors[2].tobytes())

    def test_rejects_collapsed_or_malformed_input(self):
        for points, polygon, ids in (
                (np.zeros_like(POINTS), PAIR, [0, 0, 0]),
                (POINTS, np.array([0, 1, 2]), [0, 0, 0]),
                (POINTS, PAIR, [0, 0, -1]),
                (POINTS, PAIR, [0, 0, 1]),
                (POINTS, PAIR, [0, 0])):
            with self.subTest(polygon=polygon, ids=ids), self.assertRaises(ValueError):
                lod_normals.corrected(points, polygon, POINT, np.zeros((1, 3)), np.array(ids, 'i'))

    def test_rejects_unsupported_layers_and_unreferenced_errors(self):
        root, layer, _ = fixture()
        layer.elems[1].props[0] = b'Direct'
        with self.assertRaisesRegex(ValueError, 'indexed'):
            lod_normals.repair_layers(root)
        with self.assertRaisesRegex(ValueError, 'mapping'):
            lod_normals.corrected(POINTS, PAIR, b'ByPolygon', np.zeros((2, 3)), np.zeros(2, 'i'))
        with self.assertRaisesRegex(ValueError, 'without a triangle'):
            lod_normals.corrected(POINTS, PAIR, POINT, np.zeros((2, 3)), np.zeros(3, 'i'))

    def test_clean_file_skips_the_writer(self):
        root, layer, _ = fixture()
        layer.elems[2].props[0][2] = 1.
        fbx = mock.Mock()
        fbx.parse_fbx.parse.return_value = root, 7400
        with mock.patch.dict(sys.modules, io_scene_fbx=fbx):
            self.assertEqual(lod_normals.repair(Path('LOD2/SK_SJ2_Sample.fbx')), 0)
        self.assertEqual(layer.elems[0].props, [POINT])
        fbx.encode_bin.write.assert_not_called()

    def test_readback_failure_keeps_original(self):
        root, _, _ = fixture()
        fbx = mock.Mock()
        fbx.parse_fbx.parse.side_effect = [(root, 7400), (None, 7400)]
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sys.modules, io_scene_fbx=fbx):
            path = Path(folder) / 'LOD1' / 'SK_SJ2_Sample.fbx'
            path.parent.mkdir()
            path.write_bytes(b'original')
            with mock.patch.object(lod_normals, '_encoded'), self.assertRaisesRegex(ValueError, 'readback'):
                lod_normals.repair(path)
            self.assertEqual(path.read_bytes(), b'original')

    def test_rejects_full_detail_and_first_pass(self):
        for path in ('FBX/SK_SJ2_Sample.fbx', 'LOD1/SK_SJ_Sample.fbx'):
            with self.assertRaises(ValueError):
                lod_normals.repair(Path(path))


if __name__ == '__main__':
    unittest.main()
