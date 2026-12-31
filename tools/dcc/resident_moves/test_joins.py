"""The hand-overs between clips and the way things leave a hand. Needs NumPy and SciPy, no clips and no Unreal.

    python -B -m unittest tools/dcc/resident_moves/test_joins.py
"""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import check_chain
    import cloth_join
    from body import HOLD, Pose, Reach
    from cast.p07 import by_the_loop, drawn_out
    from keys import Clip
except ImportError as missing:                             # moderngl and SciPy live in Saved/ResidentMoves/venv
    LACKS = f'needs {missing.name}'
else:
    LACKS = ''


def moved(*way, about=0.):
    out = np.eye(4)
    c, s = np.cos(np.radians(about)), np.sin(np.radians(about))
    out[:3, :3] = (c, -s, 0.), (s, c, 0.), (0., 0., 1.)
    out[:3, 3] = way or 0.
    return out


@unittest.skipIf(LACKS, LACKS)
class Cloth(unittest.TestCase):
    """Two delivered joints, and one cloth joint on each."""

    def setUp(self):
        self.person = SimpleNamespace(bones=2, rig=SimpleNamespace(names=['thigh_l', 'hand_l', 'cloth_000', 'cloth_001'], parent=[-1, -1, 0, 1],
                                                                   head=np.array([(0., 0., 1.), (.3, 0., 1.), (0., -.1, .8), (.3, 0., .9)])))

    def test_a_hand_that_goes_up_to_the_bowl_is_no_jump_of_cloth(self):
        sits = np.stack([moved(), moved(), moved(), moved()])
        eats = np.stack([moved(), moved(0., -.2, .3, about=60.), moved(), moved(0., -.2, .3, about=60.)])
        self.assertLess(check_chain.cloth_apart(self.person, sits, eats)[0], 1e-6)

    def test_a_hem_that_shifts_is_one(self):
        sits = np.stack([moved(), moved(), moved(), moved()])
        eats = np.stack([moved(), moved(), moved(0., .03, .04), moved()])
        mm, name, *_ = check_chain.cloth_apart(self.person, sits, eats)
        self.assertAlmostEqual(mm, 50.)
        self.assertEqual(name, 'cloth_000')

    def test_the_meal_is_among_the_hand_overs(self):
        self.assertIn(('SitDownBare', 'Eat'), check_chain.MEAL)

    def test_both_ends_take_the_wanted_shift_and_the_middle_keeps_its_own(self):
        frames = 90
        world = np.tile(np.eye(4), (frames, 4, 1, 1))
        world[:, 0] = moved(about=30.)
        parents, cell, want = np.array([0, 1]), np.array([0, 1]), np.array([(.01, 0., .02), (0., .03, 0.)])
        moves = np.full((frames, 2, 3), .05)
        for at_end in (False, True):
            cloth_join.lead(world, moves, parents, cell, want, at_end)
        for k in (0, -1):
            np.testing.assert_allclose(cloth_join.shifts(world[k], moves[k], parents), want, atol=1e-12)
        np.testing.assert_allclose(moves[45], .05)


@unittest.skipIf(LACKS, LACKS)
class Hands(unittest.TestCase):
    def setUp(self):
        def pose(t):
            return Pose(hands={'l': Reach(at=(0., 0., t), space='floor'), 'r': HOLD}, feet={'l': (t, 0., 0.), 'r': (0., 0., 0.)})

        def things(b, t):
            return {'ik_hand_l': moved(0., 0., t), 'ik_hand_gun': moved(0., 0., -t)}
        self.clip = Clip('TakeOff', 100, pose, things=things)

    def test_the_hand_draws_out_before_the_thing_drops_and_the_feet_do_not_wait(self):
        clip = drawn_out(self.clip, 'l', wait=5.)
        self.assertEqual(clip.things(None, .40)['ik_hand_l'][2, 3], .40)
        self.assertEqual(clip.things(None, .49)['ik_hand_l'][2, 3], .46)                   # it still lies where it was let go
        self.assertAlmostEqual(clip.things(None, .60)['ik_hand_l'][2, 3], .55)
        self.assertEqual(clip.things(None, .49)['ik_hand_gun'][2, 3], -.49)                 # nothing else waits
        self.assertEqual(clip.pose(.60).feet['l'][0], .60)
        aside = sum(w * r.shift[0] for w, r in clip.pose(.60).hands['l'])
        self.assertAlmostEqual(aside, .17)
        self.assertEqual(clip.pose(.40).hands['l'], [(1., Reach(at=(0., 0., .40), space='floor'))])

    def test_a_load_hangs_from_the_hand_that_holds_its_loop(self):
        loop = np.array((0., 0., 1.))
        body = SimpleNamespace(centre=np.zeros(3), solve=lambda pose: None, palm_at=lambda side: np.array((.4, -.1, .7)),
                               person=SimpleNamespace(parts={}))
        import moves
        own, moves.own_points = moves.own_points, lambda b, which: (np.array([(0., 0., 0.), loop]), None, None)
        try:
            clip = by_the_loop(body, self.clip)
        finally:
            moves.own_points = own
        held, free = clip.things(body, .46)['ik_hand_gun'], clip.things(body, .90)['ik_hand_gun']
        np.testing.assert_allclose(held[:3, :3] @ loop + held[:3, 3], (.4, -.1, .7), atol=1e-9)
        self.assertAlmostEqual(free[2, 3], -.90)
        self.assertGreater(max(w for w, r in clip.pose(.50).hands['l'] if r.grip == 'rest'), .99)


if __name__ == '__main__':
    unittest.main()
