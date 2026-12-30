"""Known good and known bad movements for check.py.

    Saved/ResidentMoves/venv/Scripts/python.exe -B -m unittest discover -s tools/dcc/resident_moves -p "test_check.py"

What needs the dumped people or a graphics card is skipped where they are missing.
"""
from pathlib import Path
import sys
import unittest

try:
    import numpy as np
    import moderngl  # noqa: F401
    import scipy  # noqa: F401
    HERE = Path(__file__).resolve().parent
    sys.path.insert(0, str(HERE))
    import person as people
    sys.path.insert(0, str(HERE))
    if 'check' in sys.modules and Path(sys.modules['check'].__file__).parent != HERE:
        del sys.modules['check']                            # the one of shuangjin_r2, from another test
    import check
    import check_all
    import check_feet
    import check_figure
    import check_gpu
    import check_walk
    from check import Clip, Solid
    from pose_rig import SIDES, between, limb, turn
    from settle import Top
    WHY = '' if (people.PEOPLE / '01.npz').is_file() else 'the people are not dumped here'
except ImportError as fault:
    WHY = f'missing: {fault.name}'
if not WHY:
    try:
        check_gpu.Card.get()
    except Exception as fault:  # noqa: BLE001  no OpenGL 4.6
        WHY = f'no graphics card: {fault}'

KEPT = {}


def person(i):
    if i not in KEPT:
        KEPT[i] = people.Person(i)
    KEPT[i].start()
    return KEPT[i]


def reach(rig, t, goal):
    """Bring a wrist to a place, the elbow on its old side, the hand turned as it was."""
    at = [rig.posed(f'{k}_{t}').copy() for k in ('upperarm', 'lowerarm', 'hand')]
    old = [rig.rotation(f'{k}_{t}').copy() for k in ('upperarm', 'lowerarm', 'hand')]
    middle, end = limb(at[0], np.asarray(goal, 'd'), np.linalg.norm(at[1] - at[0]), np.linalg.norm(at[2] - at[1]), at[1] - .5 * (at[0] + at[2]))
    rig.aim('upperarm_' + t, between(at[1] - at[0], middle - at[0]) @ old[0])
    rig.aim('lowerarm_' + t, between(at[2] - at[1], end - middle) @ old[1])
    rig.aim('hand_' + t, old[2])


def seated(p, high=.47, rise=.107):
    """A rough sit on a stool: (joint motions, Top)."""
    w = p.start()
    feet = {t: [w.posed('foot_' + t).copy()] + [w.rotation(f'{k}_{t}').copy() for k in ('foot', 'ball')] for t in 'lr'}
    old = {t: [w.rotation(f'{k}_{t}').copy() for k in ('thigh', 'calf')] + [w.posed(f'{k}_{t}').copy() for k in ('thigh', 'calf', 'foot')] for t in 'lr'}
    mid, back = .5 * (feet['l'][0] + feet['r'][0]), .40
    hip = .5 * (w.at('thigh_l') + w.at('thigh_r'))
    w.set('pelvis', r=np.eye(3), move=np.array([mid[0], mid[1] + back, high + rise]) - hip)
    for t, s in SIDES.items():
        start, (a, b, c) = w.posed('thigh_' + t), old[t][2:]
        middle, end = limb(start, np.array([mid[0] + s * .11, mid[1], feet[t][0][2]]), np.linalg.norm(b - a), np.linalg.norm(c - b), (s * .15, -1., .6))
        w.aim('thigh_' + t, between(b - a, middle - start) @ old[t][0])
        w.aim('calf_' + t, between(c - b, end - middle) @ old[t][1])
        w.aim('foot_' + t, feet[t][1])
        w.aim('ball_' + t, feet[t][2])
    return w.world().copy(), Top(mid[0], mid[1] + back + .03, high, .17, .17)


def in_belly(p, deep=.05):
    """The stance with the left wrist so many metres behind the front of the belly."""
    rig = p.start()
    belly, skin = rig.posed('spine_01'), p.parts['Body'].posed(rig.world())
    front = skin[(abs(skin[:, 0] - belly[0]) < .03) & (abs(skin[:, 2] - belly[2]) < .03)][:, 1].min()
    reach(rig, 'l', (belly[0] + .06, front + deep, belly[2]))
    return rig.world().copy()


def kinds(report):
    return {f['check'] for f in report['findings']}


@unittest.skipIf(WHY, WHY)
class Rules(unittest.TestCase):
    def test_an_interval_may_run_over_the_seam_of_a_loop(self):
        self.assertEqual(np.flatnonzero(check_feet.planted([[.5, 1.1]], 10, True) >= 0).tolist(), [0, 1, 5, 6, 7, 8, 9])
        self.assertEqual(np.flatnonzero(check_feet.planted([[0., .5]], 11, False) >= 0).tolist(), list(range(6)))

    def test_points_are_spread_over_long_triangles(self):
        x = np.array([[0., 0., 0.], [1., 0., 0.], [0., .01, 0.]])
        of, share = check_figure.scatter(x, np.array([[0, 1, 2]]), np.array([7]), .05)
        at = share @ x
        self.assertEqual(set(of), {7})
        self.assertLess(np.diff(np.sort(at[:, 0])).max(), .1)

    def test_an_arm_may_sink_deeper_near_the_shoulder(self):
        give = check.give(np.array(['fore', 'fore', 'upper', 'held']), np.array([1., 0., -1., 1.]))
        self.assertEqual(give.tolist(), [10., 45., 65., 10.])

    def test_worst_finding_comes_first_with_all_its_frames(self):
        row = lambda frame, size, limit, name: check_figure.finding('seen', frame, [0, 8], (name, 'Skirt'), (0, 0, 0), size, limit, 'mm2')
        out = check.worst([row(0, 200, 100, 'A'), row(3, 400, 100, 'A'), row(6, 900, 300, 'B')])
        self.assertEqual([(f['pieces'][0], f['size'], f['frames']) for f in out], [('A', 400, [0, 3]), ('B', 900, [6])])

    def test_the_table_names_the_worst_check(self):
        rows = [{'id': 1, 'move': 'Sit', 'passed': True, 'findings': []}, {'id': 2, 'move': 'Sit', 'passed': False, 'findings': [{'check': 'inside'}]}]
        self.assertTrue(check_all.table(rows).splitlines()[1].split() == ['Sit', '.', 'I'])


@unittest.skipIf(WHY, WHY)
class Measures(unittest.TestCase):
    def test_depth_agrees_with_a_slow_exact_measure(self):
        p = person(1)
        world = in_belly(p)
        scene = check.Scene(check.ready(p), Clip('Test', world[None]))
        scene.pose(world)
        wind, far, *_ = scene.probe.measure(*scene.boxes())
        solid = (scene.bits & check_figure.SOLID) > 0
        low, high = scene.boxes()
        run = np.searchsorted(scene.probe.start, np.arange(len(scene.goals)), side='right') - 1
        fore = np.flatnonzero(scene.name == 'fore_l')[::40]
        inside = 0
        for k in fore:
            q = scene.share[k] @ scene.points[scene.tri[scene.of[k]]]
            near = ((q > low) & (q < high)).all(axis=1)[run]
            mine = solid & ((scene.bits & scene.want[k] & 0xffff) > 0) & near
            if not mine.any():
                self.assertGreater(far[k], 1e3)
                continue
            c = scene.points[scene.tri[scene.goals[mine]]]
            a, b, d = (c - q).transpose(1, 0, 2)
            la, lb, ld = (np.linalg.norm(v, axis=1) for v in (a, b, d))
            angle = 2. * np.arctan2((a * np.cross(b, d)).sum(1), la * lb * ld + (a * b).sum(1) * ld + (b * d).sum(1) * la + (d * a).sum(1) * lb)
            self.assertAlmostEqual(wind[k], angle.sum() / (4. * np.pi), delta=.01)
            self.assertAlmostEqual(far[k], slow_distance(q, c), delta=2e-5)
            inside += wind[k] > .5
        self.assertGreater(inside, 3)

    def test_stance_tells_what_covers_what(self):
        f = check.ready(person(5)).figure
        k = {n: i for i, n in enumerate(f.names)}
        self.assertTrue(f.over[k['Full skirt'], k['Trouser leg_l']])
        self.assertTrue(f.over[k['Silk jacket > arm_l'], k['Body arm_l']])
        self.assertFalse(f.over[k['Trouser leg_l'], k['Full skirt']])
        self.assertFalse(f.over[k['Trouser leg_l'], k['Trouser leg_r']])


def slow_distance(q, c):
    """The nearest of many points on every triangle after a coarse choice, refined by projection."""
    best = np.inf
    for a, b, d in c[np.argsort(np.linalg.norm(c.mean(axis=1) - q, axis=1))[:400]]:
        n = np.cross(b - a, d - a)
        size = n @ n
        if size > 1e-24:
            u, v = np.cross(q - a, d - a) @ n / size, np.cross(b - a, q - a) @ n / size
            if u >= 0. and v >= 0. and u + v <= 1.:
                best = min(best, abs((q - a) @ n) / size ** .5)
        for s, e in ((a, b), (b, d), (d, a)):
            t = np.clip((q - s) @ (e - s) / max((e - s) @ (e - s), 1e-24), 0., 1.)
            best = min(best, np.linalg.norm(q - s - t * (e - s)))
    return best


@unittest.skipIf(WHY, WHY)
class Delivered(unittest.TestCase):
    def test_stance_and_walk_pass(self):
        for i in (1, 12, 24):
            for move in ('Stance', 'Walk'):
                with self.subTest(i=i, move=move):
                    r = check.check_clip(person(i), check.load(person(i), move))
                    self.assertEqual([check.line(f) for f in r['findings']], [])


@unittest.skipIf(WHY, WHY)
class Bad(unittest.TestCase):
    PLANT = {'l': [[0., 1.]], 'r': [[0., 1.]]}

    def report(self, p, world, name='Test', **more):
        worlds = world if world.ndim == 4 else world[None]
        return check.check_clip(p, Clip(name, worlds, plant=self.PLANT, **more))

    def test_hand_five_centimetres_in_the_belly(self):
        p = person(1)
        hand = lambda deep, name: [f for f in self.report(p, in_belly(p, deep), name)['findings'] if f['check'] == 'inside' and 'hand_l' in f['pieces'][0]]
        self.assertTrue(any(f['size'] > 25. for f in hand(.05, 'Stance')))
        self.assertFalse(hand(.03, 'Test'))                 # in a move the hand steps out before the clothes, see under.py
        self.assertTrue(hand(.14, 'Test'))

    def test_hand_beside_the_body_is_no_fault(self):
        p = person(1)
        rig = p.start()
        reach(rig, 'l', rig.posed('hand_l') + (.10, -.05, .05))
        self.assertNotIn('inside', kinds(self.report(p, rig.world().copy())))

    def test_leg_through_a_skirt(self):
        p = person(5)
        rig = p.start()
        for joint, angle in (('thigh_l', -8.), ('calf_l', 70.)):          # the shin swings back through the skirt
            rig.set(joint, turn((1., 0., 0.), angle) @ rig.turns[rig.ids[joint]])
        found = [f for f in self.report(p, rig.world().copy())['findings'] if f['check'] == 'seen']
        self.assertTrue(any(check_figure.leg(f['pieces'][0]) and 'skirt' in f['pieces'][1] for f in found), found)

    def test_foot_slides_a_centimetre(self):
        p = person(1)
        worlds = np.repeat(p.start().world()[None], 12, axis=0)
        worlds[:, :, 1, 3] += np.linspace(0., .010, 12)[:, None]
        found = [f for f in self.report(p, worlds)['findings'] if f['check'] == 'slide']
        self.assertEqual(len(found), 2)
        self.assertAlmostEqual(found[0]['size'], 10., delta=.5)

    def test_walk_at_the_wrong_speed_slides(self):
        p = person(1)
        clip = check.load(p, 'Walk')
        clip.cycle_cm *= .9
        self.assertIn('slide', kinds(check.check_clip(p, clip, checks=('feet',))))

    def test_feet_in_and_over_the_floor(self):
        p = person(1)
        for move, word in ((-.010, 'mm deep'), (.010, 'mm above')):
            world = p.start().world().copy()
            world[:, 2, 3] += move
            found = [f for f in self.report(p, world)['findings'] if f['check'] == 'floor']
            self.assertEqual({f['unit'] for f in found}, {word})

    def test_seat_at_the_right_height_too_high_and_too_low(self):
        p = person(1)
        world, top = seated(p)
        seat = lambda up: check.check_solids.seat(Top(top.x, top.y, top.z + up, .17, .17))
        sit = lambda up: [f for f in self.report(p, world, 'Sit', loop=True, solids=seat(up), top=Top(top.x, top.y, top.z + up, .17, .17))['findings'] if f['check'] == 'seat']
        self.assertEqual([check.line(f) for f in sit(0.)], [])
        self.assertTrue(any(f['unit'] == 'mm' and f['size'] > 35. for f in sit(.05)))
        self.assertTrue(any(f['unit'] == 'mm above' for f in sit(-.12)))

    def test_thigh_in_the_side_of_a_seat_and_cloth_through_a_door(self):
        p = person(1)
        world = p.start().world().copy()
        hip = p.rig.posed('thigh_l')
        box = Solid('crate', (hip[0], hip[1] - .3, .3), (hip[0] + .5, hip[1] + .3, .8))
        found = [f for f in self.report(p, world, solids=[box])['findings'] if f['check'] == 'seat']
        self.assertTrue(any(check_figure.leg(f['pieces'][0]) for f in found), found)
        door = Solid('door', (-.6, hip[1] - .02, 0.), (.6, hip[1] + .02, 2.))
        found = [f for f in self.report(p, world, solids=[door])['findings'] if f['check'] == 'seat']
        self.assertTrue(any(f['pieces'][1] == 'Door side' for f in found), found)

    def test_elbow_bent_backwards(self):
        p = person(2)
        rig = p.start()
        shoulder, elbow, wrist = (rig.posed(f'{k}_l').copy() for k in ('upperarm', 'lowerarm', 'hand'))
        back = elbow + (wrist - elbow) * (1., 1., .3) + (0., .25, 0.)
        rig.aim('lowerarm_l', between(wrist - elbow, back - elbow) @ rig.rotation('lowerarm_l'))
        found = [f for f in self.report(p, rig.world().copy())['findings'] if f['check'] == 'joint']
        self.assertIn('elbow_l', {f['pieces'][0] for f in found})

    def test_a_loop_that_jumps_at_its_seam(self):
        p = person(2)
        worlds = []
        for k in range(20):
            rig = p.start()
            rig.set('head', turn((0., 0., 1.), k) @ rig.turns[rig.ids['head']])
            worlds.append(rig.world().copy())
        found = check_feet.joints(p, Clip('Test', np.array(worlds), loop=True), check.ready(p).joints)
        self.assertEqual({tuple(f['pieces']) for f in found}, {('head', 'jump')})
        self.assertEqual(check_feet.joints(p, Clip('Test', np.array(worlds)), check.ready(p).joints), [])

    def test_a_bowl_that_floats_and_a_bowl_in_the_belly(self):
        p = person(1)
        world = p.start().world().copy()
        hand, chest = p.rig.at('middle_01_l'), p.rig.posed('spine_02')
        v, tri, rgb = check.Solid('bowl', (-.05, -.05, -.03), (.05, .05, .03)).mesh()
        m = world[p.rig.ids['hand_l']]
        put = lambda at: [('Bowl', 'ik_hand_l', v + np.linalg.solve(m, np.r_[at, 1.])[:3], tri, rgb)]
        world[p.rig.ids['ik_hand_l']] = m
        held = m[:3, :3] @ hand + m[:3, 3]
        self.assertNotIn('grasp', kinds(self.report(p, world, things=put(held + (.04, 0., 0.)))))
        self.assertIn('grasp', kinds(self.report(p, world, things=put(held + (.30, 0., 0.)))))
        found = self.report(p, world, things=put(chest))['findings']
        self.assertTrue(any(f['check'] == 'inside' and f['pieces'][0] == 'Bowl' for f in found), found)

    def test_hidden_things_are_not_measured(self):
        p = person(3)                                       # the adze in his right hand
        world = p.start().world().copy()
        rig = p.start()
        reach(rig, 'r', rig.posed('spine_01') + (0., -.10, 0.))
        world = rig.world().copy()
        hide = {'Equipment': p.parts['Equipment'].held == 2}
        shown, hidden = (self.report(p, world, 'Stance', hide=hide, aside=a)['findings'] for a in (False, True))
        held = lambda rows: [f for f in rows if f['pieces'][0] == 'Held r']
        self.assertTrue(held(shown))
        self.assertFalse(held(hidden))


if __name__ == '__main__':
    unittest.main()
