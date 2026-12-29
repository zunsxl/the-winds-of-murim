"""The costume rules on a small made-up figure. Needs NumPy only, no art files."""

import hashlib
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proof_rules as rules  # noqa: E402

NAMES = ["head", "spine_01", "calf_twist_01_l", "foot_l", "calf_twist_01_r", "foot_r", "hair_back_01"]


def figure():
    """Two quads and a triangle high on the back, one of them hair, and a triangle at each foot and at the thigh."""
    v = np.array([[0, .05, 1.30], [.02, .05, 1.30], [.02, .05, 1.32], [0, .05, 1.32],  # costume
                  [.05, .10, 1.30], [.07, .10, 1.30], [.07, .10, 1.32], [.05, .10, 1.32],  # hair
                  [.1, 0, .02], [.12, 0, .02], [.1, 0, .04], [-.1, 0, .02], [-.12, 0, .02], [-.1, 0, .04],
                  [.1, 0, .65], [.12, 0, .65], [.1, 0, .67]], float)
    polygons = [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10), (11, 12, 13), (14, 15, 16)]
    size = np.array([len(p) for p in polygons])
    loop_v = np.concatenate(polygons)
    source = dict(v=v, poly_size=size, poly_start=np.cumsum(size) - size, loop_v=loop_v, loop_uv=v[loop_v][:, [0, 2]],
                  loop_n=np.tile([0., 1., 0.], (len(loop_v), 1)), loop_colour=np.full((len(loop_v), 4), .5), poly_slot=np.array(["M_SJ_HuaYan_Body"] * 5))
    faces = np.array([(0, 1, 2), (0, 2, 3), (4, 5, 7), (5, 6, 7), (8, 9, 10), (11, 12, 13), (14, 15, 16)])
    copy = dict(v=v.copy(), faces=faces, uv=v[faces][:, :, [0, 2]], normal=np.tile([0., 1., 0.], (len(faces), 3, 1)),
                colour=np.full((len(faces), 3, 4), .5),
                slot=np.array(["M_SJ_HuaYan_Body", "M_SJ_HuaYan_Body", "M_SJ_HuaYan_Hair", "M_SJ_HuaYan_Hair"] + ["M_SJ_HuaYan_Body"] * 3))
    before = np.zeros((len(v), len(NAMES)))
    before[:, 1] = 1.
    before[8:14] = 0.
    before[8:11, 2] = before[11:14, 4] = 1.
    after = before.copy()
    after[4:8] = 0.
    after[4:8, 6] = 1.
    after[8:14] = 0.
    after[8:11, 3] = after[11:14, 5] = 1.
    loose = np.zeros(len(v), bool)
    loose[4:8] = True
    return source, copy, before, after, loose


class HipProof(unittest.TestCase):
    """One permitted row, another in the same triangle and a third below the brush."""

    def setUp(self):
        source, self.copy, before, prior, self.loose = figure()
        self.names = NAMES + ['pelvis', 'thigh_l', 'thigh_twist_01_l', 'thigh_r', 'thigh_twist_01_r']
        source['v'][14:16, 2] = [.79, .81]
        self.copy['v'] = source['v'].copy()
        self.source = source
        self.before, self.prior = [np.pad(a, ((0, 0), (0, 5))) for a in (before, prior)]
        for a in (self.before, self.prior):
            a[14:, 1] = .2
            a[14:, 7:9] = [.35, .45]
        source['w'] = self.before
        self.rig = self.prior.copy()
        self.rig[14, 7:9] = [.5, .3]
        old = hashlib.sha256('\0'.join(self.names).encode() + self.prior.astype('<f4').tobytes()).hexdigest()
        edit = hashlib.sha256(bytes([14, 0, 0, 0]) + np.array([.5, .3, 0., 0., 0.], '<f4').tobytes()).hexdigest()
        pins = mock.patch.multiple(rules, PREVIOUS_SKIN=old, HIP_EDIT=edit)
        pins.start()
        self.addCleanup(pins.stop)

    def test_only_pinned_hip_rows_reach_the_exports(self):
        hips, report, faults = rules.proven_hips(self.source, self.rig, self.names)
        self.assertEqual((report['vertices'], faults), (1, []))
        self.assertEqual(hips[0].tolist(), [14])
        args = self.names, self.loose
        counts, faults = rules.weights(self.source['v'], self.before, self.rig, *args, hips=hips)
        self.assertEqual((counts['hipsAndThighs'], faults), (1, []))
        # A replay of the old rig must fail too, even though it still matches the study at the hip.
        self.assertTrue(rules.weights(self.source['v'], self.before, self.prior, *args, hips=hips)[1])
        refused = rules.wrong_copies(self.source, self.copy, self.before, self.rig, *args, hips)
        self.assertEqual(len(refused), 11)
        self.assertTrue(all(refused.values()), refused)

    def test_a_region_or_joint_name_alone_never_authorises_a_change(self):
        for row, take, give in [(14, 7, 8), (14, 8, 10), (14, 1, 7), (15, 7, 8), (16, 7, 8), (4, 6, 1), (8, 3, 2)]:
            with self.subTest(row=row, take=take, give=give):
                wrong = self.rig.copy()
                wrong[row, take] -= .001
                wrong[row, give] += .001
                hips, _, faults = rules.proven_hips(self.source, wrong, self.names)
                self.assertTrue(faults)
                self.assertIsNone(hips)
        self.assertTrue(rules.proven_hips(self.source, self.rig[:-1], self.names)[2])
        self.source['poly_slot'][-1] = 'M_SJ_HuaYan_Jewelry'
        self.assertTrue(rules.proven_hips(self.source, self.rig, self.names)[2])


class Rules(unittest.TestCase):
    def setUp(self):
        self.source, self.copy, self.before, self.after, self.loose = figure()

    def weigh(self, after):
        return rules.weights(self.source["v"], self.before, after, NAMES, self.loose)

    def test_an_honest_copy_passes_even_with_quads_cut_the_other_way(self):
        report, faults = rules.surface(self.source, self.copy)
        self.assertEqual(faults, [])
        self.assertEqual(report["maxNormalDegrees"], 0.)
        counts, faults = self.weigh(self.after)
        self.assertEqual(faults, [])
        self.assertEqual((counts["looseHair"], counts["sandalsAndAnkles"], counts["anywhereElse"]), (4, 6, 0))

    def test_every_wrong_copy_is_refused(self):
        refused = rules.wrong_copies(self.source, self.copy, self.before, self.after, NAMES, self.loose)
        self.assertEqual(len(refused), 10)
        self.assertEqual([name for name, seen in refused.items() if not seen], [])

    def test_a_corner_without_an_approved_colour_is_not_compared(self):
        self.source["loop_colour"][:4] = np.nan
        self.copy["colour"][:2] = 0.
        report, faults = rules.surface(self.source, self.copy)
        self.assertEqual((faults, report["colourFaces"]), ([], 5))

    def test_wrong_materials_and_inputs_are_refused(self):
        good = {"M_HuaYan_Body": {"settings": {"two_sided": False}, "nodes": 2, "graph": ["#0 Constant r=1.0", "FRONT_MATERIAL: #0."]},
                "MI_HuaYan_Body": {"scalars": {"SkinRoughness": 1.18}, "vectors": {"SkinReachCm": [.15, .07, .045, 1.]}}}
        pins = {"study.blend": "a" * 64}
        self.assertEqual(rules.materials(good, good) + rules.inputs(pins, pins), [])
        refused = rules.wrong_inputs(good, good, pins, pins)
        self.assertEqual(len(refused), 6)
        self.assertEqual([name for name, seen in refused.items() if not seen], [])
        self.assertEqual(len(rules.materials(good, {**good, "M_Extra": {}})), 1)
        self.assertEqual(len(rules.materials(good, {"M_HuaYan_Body": good["M_HuaYan_Body"]})), 1)
        self.assertEqual(rules.inputs(pins, {"study.blend": ""}), ["study.blend is missing"])

    def test_costume_next_to_the_hair_may_not_follow_it(self):
        self.after[0] = (0, .5, 0, 0, 0, 0, .5)
        self.assertIn("not loose hair", " ".join(self.weigh(self.after)[1]))

    def test_the_foot_may_not_take_weight_from_elsewhere(self):
        self.after[8] = (0, .2, 0, .8, 0, 0, 0)
        self.assertTrue(self.weigh(self.after)[1])

    def test_nonfinite_negative_and_tiny_fifth_influences_fail_even_on_loose_hair(self):
        for value in (np.nan, -.000001, .000001):
            with self.subTest(value=value):
                self.after[4] = [.25, .25, .25, 0., 0., value, .25]
                self.assertTrue(self.weigh(self.after)[1])

    def test_a_number_is_not_reported_for_normals_that_were_not_compared(self):
        del self.copy["normal"]
        self.assertNotIn("maxNormalDegrees", rules.surface(self.source, self.copy)[0])

    def test_runs_come_back_as_they_were(self):
        mask = np.array([1, 0, 1, 1, 0, 0, 1], bool)
        self.assertTrue(np.array_equal(rules.unpack(rules.pack(mask), 7), mask))
        self.assertEqual(rules.pack(np.zeros(3, bool)), [])


if __name__ == "__main__":
    unittest.main()
