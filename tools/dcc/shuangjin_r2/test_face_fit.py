"""Regression tests for the face, groom and garment checks. No DCC or assets needed."""
import unittest

import numpy as np

import check_face_fit as projection
import check_seen
import check_status
import face_eyes as eyes
import face_mesh
import face_mouth as mouth
import hair_refit


class LidFit(unittest.TestCase):
    def test_socket_and_wet_edge(self):
        fit = {'across': -.45, 'down': .25, 'wide': 1.15, 'high': .96}
        before, old_other = eyes.measure(24, {})
        after, other = eyes.measure(24, {'aperture': [fit, {}]})
        self.assertEqual(before.radius, after.radius)
        self.assertEqual(before.iris, after.iris)
        np.testing.assert_allclose(after.centre - before.centre, [-.45, .25])
        np.testing.assert_array_equal(other.centre, old_other.centre)
        line = eyes.rim(before)
        rings = line + eyes.rows(before)[..., None]*eyes.outward(line)
        changed = eyes.fitted(rings, line, fit)
        np.testing.assert_array_equal(rings[-1], changed[-1])
        np.testing.assert_allclose(changed[1] - changed[0], rings[1] - rings[0])
        np.testing.assert_array_equal(eyes.fitted(rings, line, {}), rings)
        with self.assertRaises(ValueError):
            eyes.fitted(rings, line, {'wide': 3.})


class BeardFit(unittest.TestCase):
    def test_lining_travels_with_both_lips(self):
        ids = np.arange(8*mouth.COUNT).reshape(8, -1)
        shifts = np.zeros((ids.size+1, 3))
        shifts[ids[1:4, :mouth.SPAN]] = (.001, .004, -.002)
        old = shifts.copy()
        kin = [[ids.size, ids[1, 3], ids[2, 4], .25]]
        lining = mouth.settle(shifts, ids, kin).reshape(8, -1, 3)
        self.assertGreater(np.linalg.norm(lining[0]), 0.)
        np.testing.assert_allclose(shifts[ids[0]], shifts[ids[1]])
        np.testing.assert_allclose(shifts[ids[0]], lining[0])
        np.testing.assert_allclose(lining[0], lining[0, -np.arange(mouth.COUNT)])
        np.testing.assert_allclose(shifts[-1], shifts[ids[1, 3]]*.75 + shifts[ids[2, 4]]*.25)
        np.testing.assert_array_equal(shifts[ids[-1]], old[ids[-1]])
        np.testing.assert_array_equal(lining[-1], 0.)

    def test_measured_smile(self):
        settings = {'upper_lip': [[79, 168], [129, 170], [179, 160]], 'parted': [[99, 171], [129, 176], [160, 168]]}
        line = mouth.line(17, settings)
        np.testing.assert_allclose(line[[0, 15, 30, 45]], [[79, 168], [129, 170], [179, 160], [129, 176]])


class JawRepair(unittest.TestCase):
    def test_two_caps_keep_separate_centres_and_weights(self):
        # Four rings around a narrow channel. Leave the end rings outside the cut.
        a = np.arange(8)*np.pi/4.
        v = np.array([(np.cos(t), np.sin(t), z) for z in (-3., -2., 0., 2., 3.) for t in a])
        tri = face_mesh.strips(5, 8)
        uv = np.arange(tri.size*2).reshape(-1, 3, 2)
        skin = face_mesh.Skin(v, tri, uv, np.zeros(len(tri)), np.eye(2)[(v[:, 2] > 0.).astype(int)])
        head = type('Head', (), {'to_chart': staticmethod(lambda q: q)})()
        face_mesh.seal(head, skin, {'at': [0, 0, 1.5], 'seal': 0})
        self.assertEqual(len(skin.v), len(v)+2)
        self.assertEqual(len(face_mesh.outline(skin.tri)), 2)
        self.assertEqual(len(skin.uv), len(skin.tri))
        np.testing.assert_allclose(sorted(skin.v[-2:, 2]), [-2., 2.])
        np.testing.assert_allclose(skin.w[-2:].sum(0), [1., 1.])
        with self.assertRaises(ValueError):
            face_mesh.seal(head, skin, {'at': [20, 20, 1.5], 'seal': 0})


class RootFit(unittest.TestCase):
    def test_only_the_root_row_travels_and_width_is_preserved(self):
        planes = np.array([-1.2, 1.1, -.25, -3.])
        points = np.array([[x, y, z] for z in planes for y in (0., 1.) for x in (-1., 1.)])
        roots = np.column_stack((np.zeros((4, 2)), planes))
        data = dict(size=np.full((4, 2), 2), p=points, root=roots)
        def surface(q):
            return q * [1., 1., 0.]
        fitted = hair_refit.seat(data, surface)
        delta = (fitted['p'] - points).reshape(4, 2, 2, 3)
        np.testing.assert_allclose(fitted['root'][:, 2], [-.55, .55, -.25, -3.])
        np.testing.assert_array_equal(delta[:, 1], 0.)
        np.testing.assert_allclose(delta[:, 0, 0], delta[:, 0, 1])
        np.testing.assert_allclose(delta[:, 0, 0], fitted['root'] - roots)
        self.assertIsNone(hair_refit.seat(fitted, surface))


class Projection(unittest.TestCase):
    def test_perspective_depth_and_first_triangle(self):
        v = np.array([[0., 0., 1.], [4., 0., 2.], [0., 4., 2.]])
        flat = v.copy()
        flat[:, 2] = 1.45
        for index, pair in enumerate(((v, flat), (flat, v))):
            z, which = projection.depth(np.vstack(pair), np.arange(6).reshape(2, 3), np.zeros(2), (5, 5))
            self.assertAlmostEqual(z[1, 1], 4./3.)
            self.assertEqual(which[1, 1], index)
            self.assertEqual(which[2, 2], 1-index)
            self.assertEqual(which[4, 4], -1)

    def test_lid_hides_an_eye_only_when_in_front(self):
        tri = np.array([[0, 1, 2]])
        p = np.array([[0., 0., 2.], [2., 0., 2.], [0., 2., 2.]])
        eye = (p, p, tri, np.array(['iris']))
        lid = (p + [0., 0., .01], p - [0., 0., .01], tri, np.array(['skin']))
        parts = {'Eyes': [eye], 'Body': [lid]}
        args = (parts, 'Eyes', lambda v: v, .5)
        self.assertEqual(projection.visible(*args), {'iris': 1.5})
        self.assertEqual(projection.visible(*args, blink=True), {})
        tear = p - [0., 0., .05]
        parts['Eyes'].append((tear, tear, tri, np.array(['tear'])))
        self.assertEqual(projection.visible(*args), {'iris': 1.5})
        self.assertEqual(projection.visible(*args, blink=True), {})


class GarmentLimit(unittest.TestCase):
    def test_slit_notes_do_not_waive_the_limit(self):
        row = {'stance_walk': {'mm2': 300, 'counts_mm2': 1}, 'strides': {'mm2': 860}}
        self.assertTrue(check_seen.within_limit(row))
        row['stance_walk']['mm2'] += 1
        self.assertFalse(check_seen.within_limit(row))


class Evidence(unittest.TestCase):
    def setUp(self):
        name = 'SK_SJ2_00_Subject'
        clips = {k: {'frames': 3} for k in ('Idle', 'Walk', 'Raise')}
        files = ['rig/' + name + '.blend', 'GLB/' + name + '.glb']
        files += [folder + '/' + name + '.fbx' for folder in ('FBX', 'LOD1', 'LOD2')]
        files += [f'Clips/A_{name}_{k}.fbx' for k in clips]
        self.native = dict(asset=name, passed=True, faults=[], sha256=dict.fromkeys(files, 'a'*64),
                           native={'seen_sha256': 'b'*64}, glb={'parts': 4}, fbx={'parts': 4},
                           gltf={'joints': 89}, levels={'LOD1': 1, 'LOD2': 2}, clip_files=clips,
                           limits={'test': {'ok': True}})
        self.hair = dict(asset=name, sha256='a'*64, max_sunk_mm=.7, max_floating_mm=.3,
                         reversed_normals=0, warnings={}, max_influences=4)
        self.seen = dict(asset=name, seen_sha256='b'*64, stance_walk={'mm2': 10}, passed=True)
        self.head = dict(asset=name, sha256='a'*64, faults=[])
        self.validator = dict(sha256='a'*64, errors=0, warnings=0)

    def status(self):
        return check_status.result(self.native, self.hair, self.head, self.seen, self.validator)[0]

    def test_missing_or_stale_section(self):
        self.assertEqual(self.status(), 'PASS')
        self.seen['seen_sha256'] = 'c'*64
        self.assertEqual(self.status(), 'INCOMPLETE')
        self.seen['seen_sha256'] = 'b'*64
        self.head['sha256'] = 'c'*64
        self.assertEqual(self.status(), 'INCOMPLETE')
        self.head['sha256'] = 'a'*64
        self.native['clip_files'].clear()
        self.assertEqual(self.status(), 'INCOMPLETE')

    def test_visible_area_and_sunk_hair_override_native_pass(self):
        self.seen['stance_walk']['mm2'] = 301
        self.assertEqual(self.status(), 'FAIL')
        self.seen['stance_walk']['mm2'] = 5
        self.hair['max_sunk_mm'] = 1.
        self.assertEqual(self.status(), 'FAIL')


if __name__ == '__main__':
    unittest.main()
