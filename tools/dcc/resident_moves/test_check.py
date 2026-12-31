"""Known good and known bad movements for check.py.

    Saved/ResidentMoves/venv/Scripts/python.exe -B -m unittest discover -s tools/dcc/resident_moves -p "test_check.py"

What needs the dumped people or a graphics card is skipped where they are missing.
"""
import json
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
    import check_cut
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
        KEPT[i] = people.Person(i, cloth=False)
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


def raw(report):
    """Faults and the raw measures behind them."""
    return report['findings'] + report['warnings']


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

    def test_a_clip_of_another_rig_is_refused(self):
        p = person(1)
        few = lambda file: len(p.rig.names) + 7
        kept, check.joints_of = check.joints_of, few
        try:
            with self.assertRaisesRegex((ValueError, FileNotFoundError), 'person_for|does not name'):
                check.load(p, 'Sit')
        finally:
            check.joints_of = kept

    def test_the_table_names_the_worst_check(self):
        rows = [{'id': 1, 'move': 'Sit', 'passed': True, 'findings': []}, {'id': 2, 'move': 'Sit', 'passed': False, 'findings': [{'check': 'inside'}]}]
        shown = lambda s: check_all.grave({'check': 'cut', 'size': 80., 'limit': 40., 'shown_s': s})
        self.assertGreater(shown(1.), shown(.1))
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
                    r = check.check_clip(person(i), check.delivered_walk(person(i)) if move == 'Walk' else check.load(person(i), move))
                    self.assertEqual([check.line(f) for f in r['findings']], [])


@unittest.skipIf(WHY, WHY)
class Sight(unittest.TestCase):
    """What a player sees as a fault, and what is only a view."""

    @staticmethod
    def shin_back(p, angle):
        rig = p.start()
        for joint, much in (('thigh_l', -.12 * angle), ('calf_l', angle)):
            rig.set(joint, turn((1., 0., 0.), much) @ rig.turns[rig.ids[joint]])
        return rig.world().copy()

    def report(self, p, world, name='Test', **more):
        return check.check_clip(p, Clip(name, world[None], **more), checks=('seen', 'inside', 'seat'))

    def test_a_shin_through_the_skirt_draws_a_line_and_one_under_the_hem_none(self):
        p = person(5)
        cut = lambda angle: [f for f in self.report(p, self.shin_back(p, angle))['findings'] if f['check'] == 'cut' and any(check_figure.leg(n) for n in f['pieces']) and 'Full skirt' in f['pieces']]
        self.assertEqual(cut(0.), [])
        self.assertGreater(max(f['size'] for f in cut(70.)), check_cut.SEEN)

    def test_the_raw_measure_at_the_line_is_a_fault_too(self):
        p = person(5)
        r = self.report(p, self.shin_back(p, 70.))
        seen = [f for f in r['warnings'] if f['check'] == 'seen' and check_figure.leg(f['pieces'][0]) and 'skirt' in f['pieces'][1]]
        self.assertTrue(seen)
        self.assertEqual({f['verdict'] for f in seen}, {'fault'})
        json.dumps(r)                                                         # no NumPy numbers in a report
        self.assertFalse(r['passed'])

    def test_hand_cut_off_by_the_belly(self):
        p = person(1)
        found = [f for f in self.report(p, in_belly(p, .09))['findings'] if f['check'] == 'cut']
        self.assertTrue(any('_l' in ''.join(f['pieces']) for f in found), found)

    def test_a_deep_measure_without_a_line_is_a_view(self):
        far = check_figure.finding('inside', 3, [0, 8.], ('Body arm_l', 'Coat'), (0., 0., 1.), 30, 10, 'mm')
        line = check_figure.finding('cut', 3, [0, 8.], ('Body arm_l', 'Coat'), (0., .4, 1.), 90, 40, 'mm of line')
        other = {**line, 'frame': 6}
        self.assertEqual(check_cut.verdict(far, [])[0], 'view')
        self.assertEqual(check_cut.verdict(far, [other])[0], 'view')
        self.assertEqual(check_cut.verdict(far, [line])[0], 'fault')         # 40 cm behind, but on the same spot of the screen
        self.assertEqual(check_cut.verdict({**far, 'place': [.4, 0., 1.]}, [line])[0], 'view')

    def test_a_crease_at_the_armpit_is_a_view_and_a_forearm_in_the_belly_a_fault(self):
        part = {'place': np.array((0., 0., 1.)), 'view': [0, 8.]}
        names = 'Body arm_l', 'Body trunk'
        deep = lambda limit: check_figure.finding('inside', 0, [0, 8.], names, (0., 0., 1.), 60, limit, 'mm')
        self.assertFalse(check_cut.beside_it(part, deep(55.), names))
        self.assertTrue(check_cut.beside_it(part, deep(10.), names))
        self.assertTrue(check_cut.beside_it(part, deep(55.), ('Body arm_l', 'Hide apron')))

    def test_two_panels_of_one_dye_draw_a_crease_and_no_cut(self):
        p = person(5)
        world = self.shin_back(p, 70.)
        ready, seen = check.ready(p), []
        for plain in (False, True):
            scene = check.Scene(ready, Clip('Test', world[None]), False)
            scene.pose(world, 0)
            if plain:
                scene.things.rgb = np.full_like(scene.things.rgb, .4)
            watch, middle = check_cut.Watch(scene), scene.middle()
            for view in check_gpu.VIEWS:
                scene.card.look(view, middle)
                watch.gather(view, middle)
            seen.append(max([r[0] for rows in watch.totals().values() for r in rows], default=0.))
        self.assertGreater(seen[0], check_cut.SEEN)
        self.assertEqual(seen[1], 0.)                                         # shading alone still differs by more than DIFFERS

    def test_an_arm_that_touches_the_end_of_its_sleeve_is_an_opening(self):
        p = person(3)
        scene = check.Scene(check.ready(p), Clip('Test', p.start().world()[None]), False)
        t = scene.things
        self.assertTrue(t.end.any() and not t.end.all())
        self.assertTrue((t.group[t.who[t.end]] == 'cloth').all())
        for a, b in np.argwhere(t.sleeve):
            self.assertEqual(sorted((t.group[a], t.group[b])), ['Body', 'cloth'])

    def test_what_one_finds_in_the_whole_figure(self):
        cut = lambda **more: check_cut.far({'check': 'cut', 'pieces': ('Body hand_l', 'Coat'), 'size': 150., 'patch_mm': 0, 'strong_mm': 0, 'gone_mm': 0, 'patch_mm2': 0., **more})
        self.assertFalse(cut())
        self.assertTrue(cut(patch_mm=120))
        self.assertTrue(cut(size=400.))
        self.assertFalse(cut(strong_mm=140))                                  # an edge between two layers, however plain
        self.assertTrue(cut(strong_mm=140, patch_mm2=3000.))
        self.assertTrue(cut(strong_mm=140, gone_mm=50))
        self.assertFalse(cut(strong_mm=140, gone_mm=50, pieces=('Body trunk', 'Coat')))
        rows = [{'id': 1, 'key': '1', 'move': 'Sit', 'findings': [{'check': 'cut', 'size': s, 'limit': 40., 'shown_s': 1., 'far': far} for s, far in ((300., False), (60., True))]}]
        self.assertEqual([f['size'] for f in check_all.ranked(rows)], [60., 300.])

    def test_flecks_of_a_lower_layer_are_a_blotch_and_layers_in_order_none(self):
        p = person(5)                                                         # her skirt spread over a table that reaches up to her knees
        hip = p.start().posed('thigh_l')
        clip = Clip('Test', p.start().world()[None], top=Top(hip[0], hip[1], .60, 1., 1.))
        self.assertNotIn('blotch', kinds(check.check_clip(p, clip, checks=('seen', 'inside', 'seat'))))
        scene = check.Scene(check.ready(p), clip, False)
        scene.pose(clip.worlds[0], 0)
        view, middle = (0, 35.), scene.middle()
        scene.card.look(view, middle)
        size = lambda: (check_cut.blotches(scene, view, middle) or (0.,))[0]
        self.assertLess(size(), .5 * check_cut.BLOTCH)
        shown = np.unique(check_cut.front(scene, view).astype('i8')) - 1
        shown = shown[(shown >= 0) & scene.pressed[1][np.maximum(shown, 0)]]
        self.assertGreater(len(shown), 200)
        scene.things.who[shown[::12]] = scene.things.names.index('Silk jacket')
        scene.things.rgb[shown[::12]] = 1., 0., 0.
        self.assertGreater(size(), check_cut.BLOTCH)

    def test_a_small_cut_that_flashes_up_is_a_view_and_a_large_one_not(self):
        p = person(5)
        still, bad = p.start().world().copy(), self.shin_back(p, 70.)
        worlds = np.repeat(still[None], 24, axis=0)
        worlds[12] = bad
        cut = lambda: [f for f in check.check_clip(p, Clip('Test', worlds), checks=('seen',))['findings'] if f['check'] == 'cut']
        least = lambda f: max(f['limit'], check_cut.LONG)
        kept = check_cut.BRIEF
        try:
            self.assertEqual({f['frames'][0] for f in cut()} | {12}, {12})
            check_cut.BRIEF = 0.
            every = cut()
        finally:
            check_cut.BRIEF = kept
        self.assertTrue(any(f['size'] < least(f) for f in every))
        self.assertTrue(all(f['size'] >= least(f) for f in cut()))

    def test_cloth_that_pops(self):
        p = person(1)
        rig = p.rig
        from pose_rig import Rig
        rest = np.concatenate((rig.rest, np.eye(4)[None]))
        rest[-1, :3, 3] = rig.at('thigh_l')
        fake = type('Dressed', (), {'rig': Rig(rig.names + ['cloth_000'], [rig.names[k] if k >= 0 else '' for k in rig.parent] + ['pelvis'], rest), 'start': p.start})()
        worlds = np.repeat(np.concatenate((p.start().world(), p.rig.world()[rig.ids['pelvis']][None]))[None], 20, axis=0)
        usual = check.ready(p).joints
        worlds[:, -1, 0, 3] += .002 * np.arange(20)
        self.assertEqual(check_feet.joints(fake, Clip('Test', worlds), usual), [])
        worlds[10, -1, 0, 3] += .06
        self.assertEqual({tuple(f['pieces']) for f in check_feet.joints(fake, Clip('Test', worlds), usual)}, {('cloth_000', 'jump')})

    def test_a_look_into_the_hollow_body(self):
        p = person(5)
        world = np.eye(4)
        world[:3, :3] = turn((1., 0., 0.), 90.)                               # lying on her back, seen from her feet
        r = self.report(p, world @ p.start().world())
        self.assertIn('hole', kinds(r))
        self.assertNotIn('hole', kinds(self.report(p, p.start().world().copy())))

    def test_a_sliver_is_narrower_than_a_patch(self):
        shown = np.zeros((200, 200), 'u4')
        shown[100:] = 1
        shown[98:100] = 2                                                     # two pixels of a third thing between 0 and 1
        col = np.arange(40, 160)
        self.assertLess(check_cut.width(shown, np.arange(3), col, np.full(120, 99), (1, 2)), check_cut.SLIVER)
        shown[80:100] = 2
        self.assertGreater(check_cut.width(shown, np.arange(3), col, np.full(120, 99), (1, 2)), check_cut.SLIVER)

    def test_a_pressed_thigh_is_a_view_and_a_vanished_arm_a_fault(self):
        row = lambda name, on, size, unit='mm': check.check_solids.cut_off(check_figure.finding('seat', 0, None, (name, on), (0, 0, 0), size, 25, unit))
        self.assertFalse(row('Trouser leg_l', 'Seat', 50.))
        self.assertTrue(row('Body arm_l', 'Bed', 60.))
        self.assertTrue(row('Trouser leg_l', 'Door', 12.))
        self.assertTrue(row('Jacket skirt', 'Seat side', 60., 'mm of line'))
        self.assertFalse(row('Lowered hood', 'Pillow side', 60., 'mm of line'))
        self.assertTrue(row('Body head', 'Pillow below', 43., 'mm above'))


@unittest.skipIf(WHY, WHY)
class Bad(unittest.TestCase):
    PLANT = {'l': [[0., 1.]], 'r': [[0., 1.]]}

    def report(self, p, world, name='Test', **more):
        worlds = world if world.ndim == 4 else world[None]
        return check.check_clip(p, Clip(name, worlds, plant=self.PLANT, **more))

    def test_hand_five_centimetres_in_the_belly(self):
        p = person(1)
        hand = lambda deep, name: [f for f in raw(self.report(p, in_belly(p, deep), name)) if f['check'] == 'inside' and 'hand_l' in f['pieces'][0]]
        self.assertTrue(any(f['size'] > 25. for f in hand(.05, 'Stance')))
        self.assertFalse(hand(.03, 'Test'))                 # in a move the hand steps out before the clothes, see under.py

    def test_the_line_shows_a_hand_that_the_drawing_order_cannot_save(self):
        p = person(1)
        cut = lambda deep: [f for f in self.report(p, in_belly(p, deep))['findings'] if f['check'] == 'cut' and any('hand_l' in n for n in f['pieces'])]
        self.assertTrue(any('Rust sash' in f['pieces'] for f in cut(.14)))    # the sash goes across the back of the hand

    def test_hand_beside_the_body_is_no_fault(self):
        p = person(1)
        rig = p.start()
        reach(rig, 'l', rig.posed('hand_l') + (.10, -.05, .05))
        r = self.report(p, rig.world().copy())
        self.assertNotIn('inside', {f['check'] for f in raw(r)})
        self.assertNotIn('cut', kinds(r))

    def test_leg_through_a_skirt(self):
        p = person(5)
        rig = p.start()
        for joint, angle in (('thigh_l', -8.), ('calf_l', 70.)):          # the shin swings back through the skirt
            rig.set(joint, turn((1., 0., 0.), angle) @ rig.turns[rig.ids[joint]])
        report = self.report(p, rig.world().copy())
        found = [f for f in raw(report) if f['check'] == 'seen']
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
        clip = check.delivered_walk(p)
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
        sit = lambda up: [f for f in raw(self.report(p, world, 'Sit', loop=True, solids=seat(up), top=Top(top.x, top.y, top.z + up, .17, .17))) if f['check'] == 'seat']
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
        found = raw(self.report(p, world, things=put(chest)))
        self.assertTrue(any(f['check'] == 'inside' and f['pieces'][0] == 'Bowl' for f in found), found)

    def test_hidden_things_are_not_measured(self):
        p = person(3)                                       # the adze in his right hand
        world = p.start().world().copy()
        rig = p.start()
        reach(rig, 'r', rig.posed('spine_01') + (0., -.10, 0.))
        world = rig.world().copy()
        hide = {'Equipment': p.parts['Equipment'].held == 2}
        shown, hidden = (raw(self.report(p, world, 'Stance', hide=hide, aside=a)) for a in (False, True))
        held = lambda rows: [f for f in rows if f['pieces'][0] == 'Held r']
        self.assertTrue(held(shown))
        self.assertFalse(held(hidden))


if __name__ == '__main__':
    unittest.main()
