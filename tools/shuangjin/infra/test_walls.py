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



class CopingTests(unittest.TestCase):
    """The end of a wall steps down in level courses onto a stone in the ground. It used to be a coping slid down a slope."""

    def test_a_falling_top_goes_down_in_level_courses(self):
        r = walls.Run([[0, 0, 3.0, 1], [6, 0, 2.8, 1], [8, 0, 1.6, 1]])
        low = walls.steps(r)
        self.assertGreaterEqual(low[0][0], 5.5)                     # the first six metres follow their gentle grade
        self.assertAlmostEqual(low[-1][1], r.len)
        for (a, b, z), (c, _, y) in zip(low, low[1:]):
            self.assertAlmostEqual(b, c)
            self.assertLessEqual(z - y, walls.DROP + .05)
            self.assertGreater(b - a, .3)
        for a, b, z in low:
            self.assertGreaterEqual(z, float(r.top(np.linspace(a, b, 9)).max()) - 1e-6)  # never lower than the ground it holds
        self.assertEqual(walls.steps(walls.Run([[0, 0, 3., 1], [9, 0, 2., 1]])), [])

    def test_no_cap_stone_tilts_and_the_end_stands_in_the_ground(self):
        r = walls.Run([[225, 275, 3.0, 2.2], [229, 275, 3.0, 2.2], [231, 275, 1.9, 1.6]])
        m = kit.Mesh("end")
        walls.cap_wall(m, r, np.random.default_rng(3), .42, .14, .05, "Stone_Ashlar", (True, True))
        v = np.vstack(m.v)
        for f in m.faces:
            q = v[list(f)]
            n = np.cross(q[1] - q[0], q[2] - q[0])
            if np.linalg.norm(n) > .02 and n[2] > .5 * np.linalg.norm(n):  # the large upward faces
                self.assertGreater(n[2] / np.linalg.norm(n), .99)
        for x in (.18, 5.85):
            at = np.abs(v[:, 0] - x) < .3
            self.assertLess(v[at, 2].min(), (2.2 if x < 1 else 1.6) - .3)

    def test_two_walls_share_one_cap_at_a_corner(self):
        """Their copings used to run through one another as crossed wedges, at almost four hundred corners."""
        a = walls.Run([[230, 275, 3., 2], [234, 275, 3., 2]])
        for turn in (40, 60, 90, 130):
            w = np.radians(turn)
            b = walls.Run([[234, 275, 3.1, 2], [234 - 3 * np.cos(w), 275 - 3 * np.sin(w), 3.1, 2]])
            trims, stones = walls.corners([a, b])
            (outline, top, low, _), = stones
            self.assertAlmostEqual(top, 3.1)
            self.assertAlmostEqual(low, 3.0)
            quads = []
            for r, (t0, t1) in ((a, trims[0]), (b, trims[1])):
                ends = [r.at(u, o, 0.)[:2] for u, o in ((t0, .05), (r.len - t1, .05), (r.len - t1, -.41), (t0, -.41))]
                g = np.linspace(.02, .98, 24)
                quads.append(np.array([ends[0] + (ends[1] - ends[0]) * u + (ends[3] - ends[0]) * v for u in g for v in g]))
            gap = np.linalg.norm(quads[0][:, None] - quads[1][None], axis=2).min()
            self.assertGreater(gap, .03, turn)                      # they no longer meet: the corner stone lies between
            for r, u in ((a, a.len - trims[0][1]), (b, trims[1][0])):
                self.assertLess(np.linalg.norm(outline - r.at(u, .05, 0.)[:2], axis=1).min(), .08)
        straight = walls.Run([[234, 275, 3., 2], [238, 275.2, 3., 2]])
        self.assertEqual(walls.corners([a, straight])[1], [])

    def test_the_caps_of_a_plinth_lie_in_one_line(self):
        m = kit.Mesh("plinth")
        r = walls.Run([[225, 275, 1.0, 0], [232, 275, 1.0, 0]])
        walls.coping(m, r, lambda u: 1.0, np.random.default_rng(8), .18, .12, .21, lens=(.7, 1.3), fitted=True)
        front = []
        for q, _ in pieces(m):
            for end in (q[:, 0] < q[:, 0].min() + .01, q[:, 0] > q[:, 0].max() - .01):
                front.append((q[end, 1].max(), q[end, 2].max()))
        self.assertLess(np.ptp(front, axis=0).max(), .008)          # a broken corner had set them back by up to 11 cm


if __name__ == "__main__":
    unittest.main()
