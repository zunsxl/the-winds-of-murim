"""Heads with known damage for check_head.py. No Blender, no working caches. It takes less than a minute.

    python -B tools/dcc/shuangjin_r2/test_check_head.py

The head is the watchman (24) of the pinned first pass, and Face's own code opens the eyes and the mouth, with plain
settings. Only the triangulation of Blender has a stand-in here. The first pass painted each of the watchman's eyes on
the back wall of a deep slot behind the lids. A real eyeball fills that slot now. The first version of the check took the
walls of the slot for lost skin.
"""
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock

import numpy as np
from scipy.spatial import cKDTree, Delaunay

import audit_r2
import check_head
import core
import face_eyes
import face_mesh
import face_mouth

PERSON = core.person(24)
if audit_r2.first_glb(PERSON).open('rb').read(4) != b'glTF':
    raise unittest.SkipTest('The model of the first pass is a Git LFS pointer here')
OLD = check_head.read(audit_r2.first_glb(PERSON), PERSON.key)
HEAD = check_head.chart(PERSON, OLD)
MM = HEAD.unit * 1000.                          # millimetres in one unit of the chart


def triangulate(points, lines, *_):
    """delaunay_2d_cdt of Blender for points that all differ: triangles that keep every given line as an edge."""
    xy = np.array(points, 'd')
    turn = lambda a, b, c: np.cross(np.append(xy[b] - xy[a], 0.), np.append(xy[c] - xy[a], 0.))[2]
    apart = lambda a, b, c, d: turn(a, b, c) * turn(a, b, d) < 0.
    crosses = lambda a, b, c, d: len({a, b, c, d}) == 4 and apart(a, b, c, d) and apart(c, d, a, b)
    faces, sides = {}, {}                       # the triangle on the left of each edge, and its third point

    def put(k, a, b, c):
        faces[k] = (a, b, c) if turn(a, b, c) > 0. else (a, c, b)
        a, b, c = faces[k]
        sides.update({(a, b): (k, c), (b, c): (k, a), (c, a): (k, b)})

    for k, face in enumerate(Delaunay(xy).simplices.tolist()):
        put(k, *face)
    for a, b in lines:
        # Turn each edge that crosses the line, until none does.
        todo = [] if (a, b) in sides or (b, a) in sides else [e for e in sides if e[0] < e[1] and crosses(a, b, *e)]
        for _ in range(5000):
            if not todo:
                break
            c, d = todo.pop(0)
            (left, p), (right, q) = sides[c, d], sides[d, c]
            if not crosses(p, q, c, d):         # the two triangles make a dent, so this edge has to wait
                todo.append((c, d))
                continue
            del sides[c, d], sides[d, c]
            put(left, p, q, d)
            put(right, p, c, q)
            if crosses(a, b, p, q):
                todo.append((p, q))
    return points, [], list(faces.values()), [[k] for k in range(len(points))], [], []


def built():
    """The head as Face delivers it, without weights and hair. Also both eyes, and the points of both lids."""
    skin = face_mesh.Skin(HEAD.v.copy(), HEAD.tri, HEAD.uv.copy(), HEAD.face.astype('i8'), np.zeros((len(HEAD.v), 2)))
    face_mesh.refine(skin, np.flatnonzero(skin.mat == 1))
    eyes, lids = face_eyes.measure(PERSON.i, {}), []
    for eye in eyes:
        loop = face_eyes.rim(eye)
        eye.sheet = face_mesh.Front(HEAD, skin, (*(loop.min(axis=0) - 30.), *(loop.max(axis=0) + 30.)))
        lids.append(face_eyes.cut(HEAD, skin, eye, {}))
    _, lining, lips = face_mouth.cut(HEAD, skin, PERSON.i, {})
    ids = skin.compact()
    mouth = face_mouth.interior(PERSON.i, lining, lips, {})
    balls = [face_eyes.ball(eye)[:2] for eye in eyes]
    share = OLD.share[cKDTree(OLD.v).query(skin.v)[1]]
    rest = dict(Eyes=np.vstack([HEAD.to_world(q)[tri] for q, tri in balls]), Mouth=HEAD.to_world(mouth['q'])[mouth['faces']])
    body = SimpleNamespace(v=skin.v, tri=skin.tri, uv=skin.uv, face=skin.mat == 1, share=share, joint=OLD.joint, rest=rest)
    return body, eyes, [ids[lid] for lid in lids]


BLENDER = {'mathutils': ModuleType('mathutils'), 'mathutils.geometry': ModuleType('mathutils.geometry')}
BLENDER['mathutils.geometry'].delaunay_2d_cdt = triangulate
with mock.patch.dict(sys.modules, BLENDER):
    NEW, EYES, LIDS = built()


def changed(**new):
    return SimpleNamespace(**{**vars(NEW), **new})


def without(gone):
    """The new head without these triangles."""
    return changed(tri=NEW.tri[~gone], uv=NEW.uv[~gone], face=NEW.face[~gone])


def pressed(eye, depth, reach):
    """The new head with the skin around one eye pushed in: all of it within the reach, nothing from 6 mm further on."""
    q = HEAD.to_chart(NEW.v)
    far = np.linalg.norm(q[:, :2] - eye.centre, axis=1) * MM
    v = NEW.v.copy()
    v[:, 1] += depth * .001 * np.clip((reach + 6. - far) / 6., 0., 1.) * (q[:, 2] < 100.)
    return changed(v=v)


def eyeballs(body, size, back=0.):
    """The same head with larger eyeballs, moved back by some millimetres."""
    both = body.rest['Eyes'].reshape(2, -1, 3, 3)
    middle = both.mean(axis=(1, 2), keepdims=True)
    both = middle + (both - middle) * size + (0., back * .001, 0.)
    return SimpleNamespace(**{**vars(body), 'rest': {**body.rest, 'Eyes': both.reshape(-1, 3, 3)}})


def check(new, *declared):
    """The entry of head.json. The settings in cast/ stay out of it, so work on a person cannot change this test."""
    with mock.patch.object(core, 'settings', lambda i, kind: list(declared) if kind == 'head' else {}):
        return check_head.summary(PERSON, *check_head.compare(PERSON, OLD, new))


WHOLE = check(NEW)


class Eyeballs(unittest.TestCase):
    def test_a_real_eye_may_fill_the_painted_slot(self):
        self.assertEqual(WHOLE['faults'], [])
        self.assertGreater(WHOLE['points_inside_the_eyes'], 0)

    def test_the_slot_counts_without_its_eyeball(self):
        found = check(changed(rest=dict(Mouth=NEW.rest['Mouth'])))
        self.assertEqual(found['points_inside_the_eyes'], 0)
        self.assertGreater(found['areas']['lids']['missing']['mm'], check_head.LIMIT['lids'])
        self.assertTrue(found['faults'])

    def test_pressed_lids_are_found_whatever_the_eyeball_does(self):
        """An eyeball that stays in place, one that swallows the old lids, and one that moves back with them."""
        for reach, size, back in ((12., 1., 0.), (10., 2.2, 0.), (20., 1., 10.)):
            with self.subTest(reach=reach, size=size, back=back):
                lids = check(eyeballs(pressed(EYES[1], 10., reach), size, back))['areas']['lids']['missing']
                self.assertGreater(lids['over'], 0)
                self.assertGreater(lids['at_mm'][0], 0, 'the pressed eye is the left one')


    def test_a_declared_row_keeps_these_rules(self):
        """A row over the lids changes their limit. The slot still does not count, and pressed lids still do."""
        centre = (NEW.v[LIDS[1].ravel()].mean(axis=0) - HEAD.nose) * 1000.
        row = dict(area='left lids', why='Test', limit_mm=8, centre=centre.tolist(), radius_mm=32)
        found = check(NEW, row)
        self.assertEqual([text for text in found['faults'] if 'left lids' in text], [])
        self.assertEqual(found['points_inside_the_eyes'], WHOLE['points_inside_the_eyes'])
        self.assertGreater(check(pressed(EYES[1], 10., 12.), row)['areas']['left lids']['missing']['over'], 0)


class OpenEdges(unittest.TestCase):
    def test_every_hole_beside_an_eye_or_the_mouth(self):
        """Three triangles that touch each other, from the lids and from around the lips."""
        q = HEAD.to_chart(NEW.v)[NEW.tri].mean(axis=1)
        below = face_mouth.line(PERSON.i, {}).mean(axis=0) + (0., 12.)
        lip = NEW.tri[np.flatnonzero((np.abs(q[:, :2] - below) < 1.5).all(axis=1) & (q[:, 2] < 60.))[0], 0]
        upper, lower = (LIDS[1][face_eyes.LIP + 1, np.argmax(up)] for up in (face_eyes.UP, 1. - face_eyes.UP))
        inner = LIDS[0][face_eyes.EDGE, 10]
        for name, side, point in (('upper lid', 'left eye', upper), ('lower lid', 'left eye', lower),
                                  ('wet edge', 'right eye', inner), ('lower lip', 'mouth', lip)):
            with self.subTest(name):
                gone = np.zeros(len(NEW.tri), bool)
                gone[np.flatnonzero((NEW.tri == point).any(axis=1))[:3]] = True
                self.assertEqual(gone.sum(), 3)
                found = check(without(gone))
                hole, = found['holes']
                self.assertLess(np.linalg.norm((NEW.v[point] - HEAD.nose) * 1000. - hole['at_mm']), 5.)
                self.assertIn(side, hole['place'])
                self.assertTrue(any('a hole in the skin' in text for text in found['faults']))

    def test_the_rims_that_face_leaves_are_no_holes(self):
        self.assertEqual(WHOLE['holes'], [])

    def test_an_eye_without_its_lining(self):
        """The rim behind the lids is still there but has another place in the mesh. Its size is then no longer right."""
        gone = np.isin(NEW.tri, LIDS[0][face_eyes.EDGE, :5]).any(axis=1)
        hole, = check(without(gone))['holes']
        self.assertIn('right eye', hole['place'])

    def test_edges_are_grouped_where_they_touch(self):
        n = np.arange(36).reshape(6, 6)
        a, b, c, d = (k.ravel() for k in (n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]))
        sheet = np.concatenate((np.stack((a, b, c), axis=1), np.stack((a, c, d), axis=1)))
        self.assertEqual([len(rim) for rim in check_head.open_rims(sheet)], [20])
        cell = np.isin(np.arange(50) % 25, 12)
        self.assertEqual(sorted(len(rim) for rim in check_head.open_rims(sheet[~cell])), [4, 20])


class Paint(unittest.TestCase):
    def test_a_place_on_the_map_with_many_corners(self):
        """Points of the face share their paint with nine corners elsewhere. The points themselves have not moved."""
        q = HEAD.to_chart(OLD.v[OLD.tri]).mean(axis=1)
        front = OLD.face & (np.abs(q[:, :2] - 128.) < 60.).all(axis=1) & (q[:, 2] < 100.)
        some = np.flatnonzero(front)[::front.sum() // 200]
        uv = np.repeat(OLD.uv[some, 0], 3, axis=0)[:, None].repeat(3, axis=1)
        depth = NEW.v[NEW.tri].mean(axis=1)[:, 1]
        far = np.argsort(np.where(NEW.face, -depth, np.inf))[:len(uv)]      # the part of the face map furthest back
        parts = ((getattr(NEW, name)[far] if name != 'uv' else uv, getattr(NEW, name)) for name in ('tri', 'uv', 'face'))
        found = check(changed(**dict(zip(('tri', 'uv', 'face'), map(np.concatenate, parts)))))
        self.assertLess(found['areas']['skin']['moved']['mm'], check_head.MOVED)


if __name__ == '__main__':
    unittest.main()
