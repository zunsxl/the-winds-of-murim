"""Plaster damage, the gate at the gallery turn and the wall beside the tower view. Plain Python, no cached meshes."""
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, walls
from tools.shuangjin.infra.test_bridges import pieces


def patch_of(sound=False, seed=9):
    m = kit.Mesh("coat")
    ax = kit.Axis(225, 275, 1, 0)
    rng = np.random.default_rng(5)
    walls.plaster(m, lambda u, o, z: ax(u, -.15 - o, z), 6., .75, lambda u: 3.8, rng, seed, .45, sound=sound)
    return m, rng


class PlasterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh, cls.rng = patch_of()
        cls.v = np.vstack(cls.mesh.v)
        cls.names = np.array(cls.mesh.slots)[cls.mesh.fmat]

    def test_each_modelled_brick_shows_one_drawn_brick(self):
        """The texture draws its own joints. They used to run across every modelled face, so bricks looked a third of their size."""
        length, height, joint, tile = walls.BRICK
        seen = 0
        for f, uv, name in zip(self.mesh.faces, self.mesh.fuv, self.names):
            n = np.cross(self.v[f[1]] - self.v[f[0]], self.v[f[2]] - self.v[f[0]])
            if name != "Brick_Grey" or abs(n[1]) < .9 * np.linalg.norm(n) or np.linalg.norm(n) < 2e-3:
                continue
            uv = np.asarray(uv)
            row = np.floor(((1 - uv[:, 1]) % tile) / height)
            self.assertEqual(len(set(row)), 1)
            u = uv[:, 0] / length + .5 * (row % 2) + .03 * np.sin(row * 2.4)  # brick_lay in surface/sets_mineral.py
            self.assertEqual(len(set(np.floor(u))), 1)
            self.assertLess(np.abs(u - np.floor(u) - .5).max() * length, (length - joint) / 2)
            self.assertLess(np.abs(((1 - uv[:, 1]) % tile) - (row + .5) * height).max(), (height - joint) / 2)
            seen += 1
        self.assertGreater(seen, 40)

    def test_the_coat_breaks_with_a_thickness_down_to_the_bricks(self):
        at = np.array([self.v[list(f)].reshape(-1, 3)[:4] for f, k in zip(self.mesh.faces, self.names) if k == "Plaster_Damp"])
        self.assertGreater(len(at), 40)
        out = -(at[..., 1] + .15)  # metres proud of the wall face
        self.assertGreater(np.ptp(out, axis=1).min(), .015)
        self.assertLess(out.min(), -.024 + .005)
        # Every lip faces the viewer: the engine draws one side only.
        n = np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0])
        self.assertLess(n[:, 1].max(), 1e-9)
        self.assertGreater(np.mean(n[:, 1] < 0), .9)  # the few level ones lie along the stone base, behind its coping

    def test_sound_plaster_shows_no_brick_and_leaves_the_next_wall_unchanged(self):
        whole, rng = patch_of(sound=True)
        self.assertNotIn("Brick_Grey", whole.slots)
        self.assertEqual(rng.random(), patch_of()[1].random())


class GateTests(unittest.TestCase):
    def test_the_beam_marks_the_turn_and_leaves_the_way_open(self):
        m = kit.Mesh("gate")
        walls.turn_gate(m, lambda p: 10.)
        v = np.vstack(m.v) * [1, -1, 1] + [225, 275, 0]
        walk = (v[:, 0] > 272.05) & (v[:, 0] < 276.) & (v[:, 2] > 10.1)
        self.assertGreaterEqual(v[walk & (v[:, 0] > 272.75), 2].min(), 12.6)
        self.assertFalse((walk & (v[:, 0] > 272.2) & (v[:, 2] < 12.)).any())
        # Both ends bear on masonry, and the hood stays under the coping of the wall it meets.
        self.assertLess(v[:, 0].min(), 271.95)
        self.assertGreater(v[:, 0].max(), 277.18)
        self.assertLess(v[:, 2].max(), 13.9)
        # SJ-03 looks through the paired openings from E291 S259. The gate has to stay north of those lines.
        eye = np.array([291., 259.])
        for s in (265.45, 266.45):
            d = np.array([277.35, s]) - eye
            at = eye[1] + d[1] * (v[:, 0] - eye[0]) / d[0]
            self.assertTrue((v[:, 1] < at - .5).all())

    def test_the_length_opposite_the_yard_is_whole_and_grazed(self):
        class Kept(Exception):
            pass
        taken = {}

        def stop(m, line, *args, **kw):
            taken.update(kw)
            raise Kept
        old = walls.stepped_screen
        walls.stepped_screen = stop
        try:
            with self.assertRaises(Kept):
                walls.slip_screen(frame.load_city(), lambda e, s: 10.)
        finally:
            walls.stepped_screen = old
        self.assertEqual(taken["special"][2]["sound"], (1,))
        self.assertTrue(taken["special"][2]["rubs"][0] and taken["special"][3]["rubs"][0])


class TowerViewTests(unittest.TestCase):
    def test_stones_beside_the_tower_view_stay_longer_than_tall_when_foreshortened(self):
        """SJ-03 sees this side at 10 to 16 degrees. Half metre field stones shrank to upright strips."""
        m = kit.Mesh("side")
        run = walls.Run([[225., 275., 0, 0], [233., 275., 0, 0]])
        walls.face(m, run, lambda u: 9.6, lambda u: 13.2, np.random.default_rng(7000), "ashlar", .2, .02, size=(.30, .44), lens=(1.3, 2.6))
        size = np.array([np.ptp(v, axis=0) for v, _ in pieces(m)])
        stones = size[(size[:, 1] < .3) & (size[:, 0] > .3)]
        self.assertGreater(len(stones), 20)
        self.assertGreater(np.median(stones[:, 0] * np.sin(np.radians(13)) / stones[:, 2]), .85)
        self.assertGreater(np.ptp(stones[:, 0]), .8)


if __name__ == "__main__":
    unittest.main()
