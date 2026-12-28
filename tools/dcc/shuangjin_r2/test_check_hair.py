"""Made-up hair cards for check_hair.py. No Blender, no GLB, no working caches. It takes a few seconds.

    python -B tools/dcc/shuangjin_r2/test_check_hair.py

A card that starts between other hair runs on the map from the tip lane to the root lane and back to the tip. With an even
number of rows the two middle rows share one V, so their faces have no area there. The delivery then moves corners of these
faces with repair_uv of the first pass, and the export writes those points twice. The first version of the reader took such
such a card for two, or took its middle for the root, and reported false faults.

HuaYan holds the rules that count for 25 only: cards that start on other cards, tips on her back, long steps, deep roots.
"""
import importlib
import sys
import unittest
from unittest import mock

import numpy as np

import check_hair
import core

RADIUS, CENTRE = .1, np.array((0., 1.6, 0.))
# How far along the card, and where on its lane: 1 is the tip, 0 the root.
PLAIN = (0., 1.), (0., 1.)
SOFT = (0., .25, .5, .75, 1.), (1., .43, .2, .43, 1.)


def outward(across, down):
    return np.stack((np.sin(down) * np.cos(across), np.cos(down), np.sin(down) * np.sin(across)), axis=-1)


def skin():
    """The triangles of a round head, facing outward."""
    across, down = np.meshgrid(np.linspace(0., 2. * np.pi, 181), np.linspace(.02, np.pi - .02, 91))
    p = outward(across, down) * RADIUS + CENTRE
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
    return np.concatenate([np.stack(t, axis=2).reshape(-1, 3, 3) for t in ((a, b, c), (a, c, d))])


SKIN = skin()


class Card:
    """One card down the side of the head. lift is its distance from the skin in mm, from root to tip."""

    def __init__(self, kind, rows, lift=(-.4, 8., 2.), way=PLAIN, length=.05, across=1., start=.8):
        self.rails = 3 if kind in ('base', 'beard', 'lip') else 2
        _, left, right, root, tip = next(lane for lane in check_hair.LANES if lane[0] == kind)
        t, side = np.linspace(0., 1., rows), np.linspace(-.5, .5, self.rails)
        down = start + t * length / RADIUS
        angle = across + side * .006 / RADIUS / np.sin(down)[:, None]
        normal = outward(angle, np.repeat(down[:, None], self.rails, axis=1))
        far = RADIUS + np.interp(t, np.linspace(0., 1., len(lift)), lift) / 1000.
        self.xyz = (normal * far[:, None, None] + CENTRE).reshape(-1, 3)
        self.normals = normal.reshape(-1, 3)
        u, v = np.broadcast_arrays(np.linspace(left, right, self.rails), (root + (tip - root) * np.interp(t, *way))[:, None])
        self.uv = np.stack((u, v), axis=-1).reshape(-1, 2).copy()
        n = np.arange(rows * self.rails).reshape(rows, self.rails)
        a, b, c, d = n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]
        self.tri = np.concatenate([np.stack(f, axis=-1).reshape(-1, 3) for f in ((a, b, c), (a, c, d))])
        self.quad = np.tile(np.arange(a.size), 2)       # the face with four sides that each triangle is half of
        p = self.xyz[self.tri]
        if (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * self.normals[self.tri[:, 0]]).sum() < 0.:
            self.tri = self.tri[:, ::-1]

    def keep(self, faces):
        """Only these faces, and only the points they use."""
        used, tri = np.unique(self.tri[faces], return_inverse=True)
        self.tri, self.quad = tri.reshape(-1, 3), self.quad[faces]
        self.xyz, self.uv, self.normals = self.xyz[used], self.uv[used], self.normals[used]
        return self

    def merged_tip(self):
        """All points of the last row in one place. deliver.py then takes away the faces without area."""
        self.xyz[-self.rails:] = self.xyz[-self.rails:].mean(axis=0)
        p = self.xyz[self.tri]
        return self.keep(np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > 2e-13)

    def short_root(self):
        """The root row loses its last corner. A card of two rails then begins with a single edge."""
        return self.keep(~(self.tri == self.rails - 1).any(axis=1))

    def cut(self, rows):
        """Only the first rows."""
        return self.keep((self.tri < rows * self.rails).all(axis=1))

    def shuffled(self):
        order = np.random.default_rng(1).permutation(len(self.xyz))
        self.xyz, self.uv, self.normals = self.xyz[order], self.uv[order], self.normals[order]
        self.tri = np.argsort(order)[self.tri]
        return self

    def delivered(self):
        """The real repair_uv of the first pass, then one point for each corner with a map place of its own, as the export writes it."""
        # The two triangles of a face share the corners on its diagonal, so the repair moves both together.
        corners, corner = np.unique(np.column_stack((np.repeat(self.quad, 3), self.tri.ravel())), axis=0, return_inverse=True)
        corner = corner.ravel()
        loops = self.uv[corners[:, 1]].astype('f')
        loops[:, 1] = 1. - loops[:, 1]                  # Blender counts V from below
        before = loops.copy()
        REPAIR(Mesh(loops, corner.reshape(-1, 3)))
        self.moved = int((loops != before).any(axis=1).sum())
        loops[:, 1] = 1. - loops[:, 1]
        rows, at, same = np.unique(np.column_stack((self.tri.ravel(), loops[corner])), axis=0, return_index=True, return_inverse=True)
        old = self.tri.ravel()[at]
        self.xyz, self.normals, self.uv, self.tri = self.xyz[old], self.normals[old], rows[:, 1:], same.reshape(-1, 3)
        return self


class Values:
    """A list of values as Blender hands it out."""

    def __init__(self, data):
        self.data = data

    def __len__(self):
        return len(self.data)

    def foreach_get(self, _, out):
        out[:] = self.data.ravel()

    def foreach_set(self, _, new):
        self.data[:] = new.reshape(self.data.shape)


class Mesh:
    """As much of a Blender mesh as repair_uv asks for."""

    def __init__(self, uv, triangles):
        self.loops, self.uv = uv, Values(uv)
        self.uv_layers = self.active = self
        self.loop_triangles = Values(triangles)

    def update(self):
        pass


def repair_uv():
    """The function from the first pass. Its module needs Blender, the function does not, so Blender has a stand-in."""
    folder = str(core.ROOT / 'tools/dcc/shuangjin_npc')
    blender = {name: mock.MagicMock() for name in ('bpy', 'bmesh', 'mathutils', 'mathutils.bvhtree', 'mathutils.geometry', 'mathutils.kdtree')}
    with mock.patch.dict(sys.modules, blender), mock.patch.object(sys, 'path', [folder, *sys.path]):
        return importlib.import_module('build').repair_uv


REPAIR = repair_uv()


def measure(*cards, neck=None):
    """The rows of check_hair.py for these cards in one mesh, behind an ordinary card that shows the order of the file.

    With the height of a neck they are judged by the rules for Hua Yan.
    """
    cards = [Card('lock', 9, (-.4, 2.), across=3.), *cards]
    base = np.cumsum([0] + [len(c.xyz) for c in cards])
    found = check_hair.measure(*(np.concatenate([getattr(c, k) for c in cards]) for k in ('xyz', 'uv', 'normals')),
                               np.concatenate([c.tri + n for c, n in zip(cards, base)]), SKIN, neck)
    return (found if neck is None else check_hair.chain(found, neck))[1:]


class TipRootTip(unittest.TestCase):
    def test_root_is_read_at_the_right_end(self):
        for kind, rows in (('lip', 7), ('lip', 8), ('beard', 8), ('lock', 9), ('lock', 10), ('fly', 6), ('base', 12)):
            with self.subTest(kind=kind, rows=rows):
                card = Card(kind, rows, way=SOFT).delivered()
                self.assertEqual(card.moved > 0, rows % 2 == 0, 'only an even number of rows needs the repair')
                found, = measure(card)
                self.assertEqual(found['warnings'], [])
                self.assertAlmostEqual(found['root_mm'], -.4, delta=.1)

    def test_a_floating_root_is_still_found(self):
        for lift, warnings in ((3., []), (6., ['floating-root'])):
            with self.subTest(lift=lift):
                found, = measure(Card('beard', 8, (lift, 8., -.3), SOFT).delivered())
                self.assertAlmostEqual(found['root_mm'], lift, delta=.1)
                self.assertEqual(found['warnings'], warnings)


class OddShapes(unittest.TestCase):
    """The three other shapes that might have confused the reader."""

    def check(self, change):
        for kind, rows, way in (('lock', 9, PLAIN), ('beard', 9, PLAIN), ('lip', 8, SOFT), ('lock', 10, SOFT)):
            with self.subTest(kind=kind, rows=rows):
                found, = measure(change(Card(kind, rows, (-.4, 2.), way)).delivered())
                self.assertEqual(found['warnings'], [])
                self.assertAlmostEqual(found['root_mm'], -.4, delta=.15)

    def test_strips_that_merge_at_the_tip(self):
        self.check(Card.merged_tip)

    def test_root_row_that_lost_a_corner(self):
        self.check(Card.short_root)

    def test_card_cut_by_the_detail_step(self):
        self.check(lambda card: card.cut(6))


class Unreadable(unittest.TestCase):
    def test_points_in_no_order(self):
        found, = measure(Card('lock', 9, (-.4, 2.)).shuffled())
        self.assertEqual(found['warnings'], ['unreadable'])


class HuaYan(unittest.TestCase):
    """The head ends at 1.5 m, so a neck at 1.5 lies below every card."""

    # A lock that leaves the skin, a strand that starts in its middle 10 mm off the skin, and one that starts on that strand.
    LOCK = dict(lift=(-.4, 10., 20.))
    STRAND = dict(lift=(10., 40.), start=1.05)
    THIRD = dict(lift=(25., 40.), start=1.3)

    def judge(self, *cards, neck=1.5):
        return measure(*(Card('lock', 9, **c) for c in cards), neck=neck)

    def test_a_chain_that_leads_to_the_skin(self):
        found = self.judge(self.THIRD, self.STRAND, self.LOCK)
        self.assertEqual([c['step'] for c in found], [2, 1, 0])
        self.assertEqual([c['warnings'] for c in found], [[], [], []])
        self.assertLess(max(c['on_card_mm'] for c in found[:2]), .2)

    def test_the_residents_keep_their_rule(self):
        found = measure(*(Card('lock', 9, **c) for c in (self.THIRD, self.STRAND, self.LOCK)))
        self.assertEqual([c['warnings'] for c in found], [['floating-root'], ['floating-root'], []])
        self.assertFalse({'step', 'root', 'faces'} & found[0].keys())

    def test_a_chain_that_ends_in_the_air(self):
        found = self.judge(self.THIRD, self.STRAND)
        self.assertEqual([(c['step'], c['warnings']) for c in found], [(None, ['floating-root'])] * 2)

    def test_two_cards_that_only_hold_each_other(self):
        found = self.judge(dict(lift=(10., 10.)), dict(lift=(10.5, 10.5), start=1.05, length=-.05))
        self.assertEqual([(c['step'], c['warnings']) for c in found], [(None, ['floating-root'])] * 2)

    def test_three_millimetres(self):
        for above, step in ((2.6, 1), (3.5, None)):
            with self.subTest(above=above):
                found = self.judge(dict(self.STRAND, lift=(10. + above, 25.)), self.LOCK)[0]
                self.assertEqual(found['step'], step)
                self.assertEqual(found['warnings'], [] if step else ['floating-root'])

    def test_a_root_on_the_dress_does_not_stand_on_the_head(self):
        found, = self.judge(self.LOCK, neck=1.69)
        self.assertEqual((found['step'], found['warnings']), (None, ['floating-root']))

    def test_a_gap_counts_only_above_the_neck(self):
        bridge = dict(lift=(-.4, 20., -.4))
        self.assertEqual(self.judge(bridge)[0]['warnings'], ['scalp-gap'])
        self.assertEqual(self.judge(bridge, neck=1.65)[0]['warnings'], [], 'its tip rests on her back')

    def test_a_long_step(self):
        for longer, resident, her in ((.004, False, False), (.026, True, False), (.045, True, True)):
            with self.subTest(longer=longer):
                card = Card('lock', 9, **self.LOCK)
                card.xyz[4 * card.rails:] += outward(1., .8 + .25 + np.pi / 2.) * longer
                self.assertEqual('stretched' in measure(card)[0]['warnings'], resident)
                self.assertEqual('stretched' in measure(card, neck=1.4)[0]['warnings'], her)

    def test_the_standard_applies_on_both_sides_of_the_skin(self):
        good = dict(reversed_normals=0, warnings={}, max_influences=4)
        for who in (core.PEOPLE[0], check_hair.audit_r2.HERO):
            for gap, depth, clean in ((.999, .999, True), (1., 0., False), (0., 1., False), (0., 5.5, False)):
                with self.subTest(asset=who.key, gap=gap, depth=depth):
                    row = dict(good, asset=core.stem(who), max_floating_mm=gap, max_sunk_mm=depth)
                    self.assertEqual(check_hair.clean(row), clean)

    def test_depth_of_the_roots(self):
        good = dict(max_floating_mm=0., reversed_normals=0, warnings={}, max_influences=4)
        her, other = core.stem(check_hair.audit_r2.HERO), core.stem(core.PEOPLE[0])
        for allowed, asset, deep, clean in ((1., her, 5.5, False), (8., her, 5.5, True), (8., her, 6.7, False), (8., other, 6.7, True), (8., other, 8.6, False)):
            with self.subTest(allowed=allowed, asset=asset, deep=deep), mock.patch.object(check_hair.audit_r2, 'UNDER_SKIN', allowed):
                self.assertEqual(check_hair.clean(dict(good, asset=asset, max_sunk_mm=deep)), clean)


if __name__ == '__main__':
    unittest.main()
