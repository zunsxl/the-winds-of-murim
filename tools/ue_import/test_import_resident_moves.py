"""Check the writer of the residents' movements without starting Unreal."""

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "tools/dcc/shuangjin_r2")]

import import_resident_moves as moves  # noqa: E402

try:
    import numpy as np
    import scipy  # noqa: F401
    from pose_rig import Rig, quaternion, turn
except ImportError:
    np = None

NAMES = ["root", "pelvis", "thigh_l", "foot_l", "hand_l"]
UP = ["", "root", "pelvis", "thigh_l", "pelvis"]


def rest():
    out = np.tile(np.eye(4), (5, 1, 1))
    out[:, :3, 3] = [(0, 0, 0), (0, .01, .95), (.09, 0, .9), (.1, .02, .08), (.4, -.1, .9)]
    out[2, :3, :3] = turn((1, 2, 3), 70.)
    return out


def sample(keys=8):
    """(rig, turns w x y z, moves, the motions pose_rig works out one key at a time)."""
    rig, turns, places, want = Rig(NAMES, UP, rest()), [], [], []
    for k in range(keys):
        rig.reset()
        rig.set("pelvis", turn((0, 0, 1), 12. * k), (0., .01 * k, -.02 * k))
        rig.set("thigh_l", turn((1, .2, 0), -25. * k))
        rig.set("foot_l", turn((1, 0, .4), 15. * k))
        turns.append([quaternion(r) for r in rig.turns])
        places.append(rig.moves.copy())
        want.append(rig.world().copy())
    return rig, np.array(turns), np.array(places), np.array(want)


def bind(rig):
    """A skeleton as Unreal has it: the same places, but axes of its own."""
    out = np.tile(np.eye(4), (len(NAMES), 1, 1))
    out[:, :3, :3] = [turn((k + 1, 1, 2 - k), 40. * k) for k in range(len(NAMES))]
    out[:, :3, 3] = 100. * rig.head * (1, -1, 1)
    return out


@unittest.skipIf(np is None, "needs NumPy and SciPy")
class Maths(unittest.TestCase):
    def test_all_keys_at_once_equal_the_rig_one_by_one(self):
        rig, turns, places, want = sample()
        np.testing.assert_allclose(moves.motions(rig, turns, places), want, atol=1e-12)

    def test_unreal_carries_a_point_to_the_mirrored_place(self):
        rig, turns, places, want = sample()
        frame = bind(rig)
        rows = moves.transfer(types.SimpleNamespace(rig=rig), frame, moves.motions(rig, turns, places))
        shown = moves.played(rows, rig.parent) @ np.linalg.inv(frame)
        point = np.array((.13, -.07, .4, 1.))
        there = np.einsum("kjab,b->kja", want, point)[..., :3] * (100, -100, 100)
        got = np.einsum("kjab,b->kja", shown, point * (100, -100, 100, 1))[..., :3]
        np.testing.assert_allclose(got, there, atol=1e-4)

    def test_quaternions_never_change_sign_between_keys(self):
        r = np.array([[turn((0, 0, 1), 20. * k)] for k in range(40)])
        q = moves.quaternions(r)
        self.assertGreater((q[1:] * q[:-1]).sum(-1).min(), .9)
        np.testing.assert_allclose(moves.matrices(q[..., [3, 0, 1, 2]]), r, atol=1e-12)

    def test_a_joint_at_rest_repeats_one_key(self):
        rig, turns, places, _ = sample()
        rows = moves.transfer(types.SimpleNamespace(rig=rig), bind(rig), moves.motions(rig, turns, places))
        hand = rows[NAMES.index("hand_l")]
        self.assertEqual(len(np.unique(hand, axis=0)), 1)
        self.assertGreater(len(np.unique(rows[NAMES.index("thigh_l")], axis=0)), 1)

    def test_a_thigh_half_a_turn_from_the_pelvis_needs_full_quaternions(self):
        parent = [-1, 0, 1]
        def leg(angle):
            rows = np.zeros((3, 9, 7), "<f4")
            rows[:, :, 6] = 1.
            rows[1, :, 3:] = moves.quaternions(np.array([turn((1, .1, 0), angle + .004 * k) for k in range(9)])[:, None])[:, 0]
            rows[2, :, 1] = 90.                            # the ankle, 90 cm below
            return rows
        self.assertGreater(moves.lost_mm(leg(179.98), parent), moves.EXACT_MM)
        self.assertLess(moves.lost_mm(leg(170.), parent), .01)

    def test_a_pitch_that_the_engine_would_snap_is_turned_away_and_no_other_joint_moves(self):
        parent = [-1, 0, 1, 1]
        world = np.tile(np.eye(4), (5, 4, 1, 1))
        for k, pitch in enumerate((80., 89.95, 90., -89.97, -90.)):
            world[k, 1, :3, :3] = turn((0, 1, 0), pitch) @ turn((1, 0, 0), 30.)
        world[:, 2:, :3, 3] = (4., 8., -90.), (-9., 2., 11.)
        out = moves.unsnapped(world, parent)
        self.assertLess(abs(out[:, 1, 2, 0]).max(), np.sin(np.radians(moves.SNAP)))
        self.assertLess(moves.astray(out, world)[1].max(), .31)
        np.testing.assert_array_equal(out[0], world[0])
        shown = moves.played(moves.local(out, parent).swapaxes(0, 1), parent)
        np.testing.assert_allclose(shown[:, 2:], world[:, 2:], atol=1e-9)

    def test_astray_measures_small_and_large_differences(self):
        a = np.eye(4)[None, None]
        for angle in (.01, 90., 180.):
            b = a.copy()
            b[0, 0, :3, :3], b[0, 0, 0, 3] = turn((1, 1, 0), angle), .02
            away, turned = moves.astray(b, a)
            self.assertAlmostEqual(float(turned[0, 0]), angle, places=6)
            self.assertAlmostEqual(float(away[0, 0]), .2)

    def test_the_box_holds_every_posed_point_and_the_scale_covers_it(self):
        rig, turns, places, want = sample()
        rng = np.random.default_rng(3)
        ids, w = rng.integers(0, 5, (400, 4)), rng.random((400, 4))
        w /= w.sum(1, keepdims=True)
        v = rng.random((400, 3)) * (.5, .3, 1.7)
        person = types.SimpleNamespace(rig=rig, parts={"Body": types.SimpleNamespace(v=v, ids=ids, w=w)})
        low, high = moves.span(moves.corners(person), want)
        m = np.einsum("knjab,nj->knab", want[:, ids], w)
        shown = (np.einsum("knab,nb->kna", m[..., :3], v) + m[..., 3])[..., :3] if m.shape[-2] == 3 else \
            (np.einsum("knab,nb->kna", m[..., :3, :3], v) + m[..., :3, 3])
        shown = shown * (100, -100, 100)
        self.assertTrue((shown.min((0, 1)) >= low - 1e-9).all() and (shown.max((0, 1)) <= high + 1e-9).all())
        row = dict(centreCm=[0, 0, 90], boundsCm=[60, 40, 180], widenedCm=dict(positive=[5, 9, 5], negative=[5, 1, 5]))
        scale = moves.scale_for(row, low, high)
        middle, half = np.array((0, 4, 90)), np.array((35, 25, 95)) * scale
        self.assertTrue((middle - half <= low + 1e-9).all() and (middle + half >= high - 1e-9).all())
        self.assertEqual(moves.scale_for(row, middle - 1, middle + 1), 1.)


@unittest.skipIf(np is None, "needs NumPy and SciPy")
class Files(unittest.TestCase):
    def read(self, frames=8, loop=False, keys=8, spoil=None):
        rig, turns, places, _ = sample(keys)
        if spoil:
            spoil(turns, places)
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "07"
            home.mkdir()
            np.savez(home / "Sit.npz", turns=turns, moves=places)
            (home / "moves.json").write_text(json.dumps(dict(id=7, key="Dyer", moves=dict(Sit=dict(frames=frames, loop=loop)))))
            return moves.read_clips(Path(tmp), types.SimpleNamespace(i=7, key="Dyer", rig=rig))

    def test_a_clip_has_one_key_more_than_frames(self):
        clips, faults = self.read(frames=7)
        self.assertEqual((faults, len(clips["Sit"][1])), ([], 8))
        self.assertIn("8 poses for 5 frames", self.read(frames=5)[1][0])

    def test_a_loop_without_its_last_key_gets_the_first_one(self):
        clips, faults = self.read(frames=8, loop=True)
        self.assertEqual(faults, [])
        np.testing.assert_array_equal(clips["Sit"][1][0], clips["Sit"][1][-1])

    def test_a_loop_that_jumps_is_refused(self):
        clips, faults = self.read(frames=7, loop=True)
        self.assertEqual(clips, {})
        self.assertIn("does not close", faults[0])

    def test_numbers_that_are_no_pose_are_refused(self):
        def nothing(turns, _):
            turns[2, 1] = 0.

        def lost(_, places):
            places[3, 1, 0] = np.nan

        for spoil in (nothing, lost):
            self.assertIn("not a valid number", self.read(frames=7, spoil=spoil)[1][0])

    def test_the_stamp_follows_the_keys_and_is_found_in_the_saved_file(self):
        rows = np.zeros((2, 3, 7), "<f4")
        mark = moves.stamp(["a", "b"], rows)
        self.assertEqual(mark, moves.stamp(["a", "b"], rows.copy()))
        rows[1, 2, 6] = 1e-3
        self.assertNotEqual(mark, moves.stamp(["a", "b"], rows))
        self.assertNotEqual(moves.stamp(["a", "b"], rows), moves.stamp(["a", "b"], rows, exact=True))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.uasset"
            self.assertFalse(moves.is_current(path, mark))
            path.write_bytes(b"\0MoveStamp\0" + mark.encode() + b"\0")
            self.assertTrue(moves.is_current(path, mark))
            self.assertFalse(moves.is_current(path, moves.stamp(["a", "b"], rows)))


class Plan(unittest.TestCase):
    def test_only_known_people_and_steps(self):
        for wrong in (["--ids", "25"], ["paint", "--ids", "1"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                moves.options(wrong)
        self.assertEqual(moves.options(["--ids", "3"]).steps, list(moves.USUAL))

    def test_only_changed_clips_are_written_and_a_failed_session_stops_the_rest(self):
        jobs = [dict(id=i, key="K", move="Sit", stamp=str(i)) for i in (1, 2, 3)]
        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(moves, "is_current", side_effect=lambda path, mark: mark == "2"), \
                mock.patch.object(moves, "launch", return_value=False) as launch:
            self.assertFalse(moves.bring_in(jobs, 1))
        launch.assert_called_once_with("import", [jobs[0]])

    def test_a_file_that_passed_is_read_again_only_after_a_change(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(moves, "CONTENT", Path(tmp)), \
                mock.patch.object(moves, "REPORT", Path(tmp) / "verify.json"):
            jobs = [dict(id=i, key="K", move="Sit", name=f"c{i}") for i in (1, 2, 3)]
            (Path(tmp) / "K").mkdir()
            for job in jobs:
                moves.asset_file(job["id"], "K", "Sit").write_bytes(bytes([job["id"]]))
            row = lambda i, ok: dict(clip=f"c{i}", ok=ok, sha256=moves.digest(moves.asset_file(i, "K", "Sit")))
            moves.write(moves.REPORT, dict(clips=[row(1, True), row(2, False), row(3, True)]))
            moves.asset_file(3, "K", "Sit").write_bytes(b"new")
            self.assertEqual(list(moves.passed(jobs)), ["c1"])

    def test_a_clip_that_misses_the_limits_keeps_its_body_once(self):
        names = ["pelvis", "cloth_00"]
        self.assertEqual(moves.thinning(names, False), [moves.THIN["cloth"], moves.THIN["body"]])
        self.assertEqual(moves.thinning(names, True)[1], (0., 0.))
        self.assertEqual(moves.thinning(names[:1], False), [])
        jobs = [dict(name=n, thin=moves.thinning(names, False)) for n in "ab"]
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.multiple(moves, WHOLE=Path(tmp) / "whole.json", REPORT=Path(tmp) / "verify.json"):
            moves.write(moves.REPORT, dict(clips=[dict(clip="a", ok=False), dict(clip="b", ok=True), dict(clip="c", ok=False)]))
            self.assertTrue(moves.spare(jobs))
            self.assertEqual(moves.whole(), {"a"})
            self.assertFalse(moves.spare(jobs))
        rows = np.zeros((2, 3, 7), "<f4")
        self.assertNotEqual(moves.stamp(names, rows), moves.stamp(names, rows, thin=moves.thinning(names, True)))

    def test_only_a_clean_finished_session_passes(self):
        done = "LogPython: [MOVES] COMPLETE"
        self.assertEqual(moves.session_faults([done]), [])
        self.assertEqual(len(moves.session_faults([])), 1)
        self.assertEqual(len(moves.session_faults(["LogPython: Error: x", done])), 1)

    def test_the_delivered_clips_are_never_written(self):
        self.assertEqual(moves.DELIVERED, ("Idle", "Walk"))


if __name__ == "__main__":
    unittest.main()
