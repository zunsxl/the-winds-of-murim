"""Check the hero clip importer and the published clip facts without launching an editor."""
import copy
import json
import math
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import import_hero_animations as clips

NAMES = {"Walk", "Jog", "Sprint", "StairUpWalk", "StairDownWalk", "StairUpJog", "StairDownJog", "StairUpSprint", "StairDownSprint",
         "Idle", "IdleShift", "JogStart", "SprintStart", "JogStopL", "JogStopR", "SprintStopL", "SprintStopR", "PivotL", "PivotR",
         "JogStopAirL", "JogStopAirR", "JogPivotL", "JogPivotR",
         "TurnL90", "TurnR90", "TurnL180", "TurnR180", "JumpRunL", "JumpRunR", "JumpRiseStand", "Fall", "Land"}
GAITS = {"Walk": (140., 1.9), "Jog": (380., 3.3), "Sprint": (590., 3.75)}


class HeroClips(unittest.TestCase):
    def setUp(self):
        self.rows = clips.load_facts()
        self.by_name = {row["name"]: row for row in self.rows}

    def read(self, change):
        """Load a changed copy of the facts."""
        data = {"schemaVersion": 1, "clips": copy.deepcopy(self.rows)}
        change(data)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "facts.json"
            path.write_text(json.dumps(data), encoding="utf8")
            return clips.load_facts(path)

    def test_every_clip_is_listed(self):
        self.assertEqual(set(self.by_name), NAMES)
        self.assertLess(clips.FACTS.stat().st_size, 64 * 1024)

    def test_gaits_hold_speed_and_cadence(self):
        for name, (speed, steps) in GAITS.items():
            row = self.by_name[name]
            self.assertAlmostEqual(row["speedCmPerSec"] / speed, 1., delta=.03)
            self.assertAlmostEqual(2. / row["durationSec"] / steps, 1., delta=.05)
            self.assertEqual(row["left"][0][0], 0.)
            self.assertIn(.5, [start for start, _ in row["right"]])

    def test_air_clips_plant_nothing(self):
        for name in ("JumpRunL", "JumpRunR", "JumpRiseStand", "Fall"):
            self.assertEqual(self.by_name[name]["left"] + self.by_name[name]["right"], [])

    def test_broken_facts_are_refused(self):
        def version(d): d["schemaVersion"] = 2
        def window(d): d["clips"][0]["left"] = [[.6, .2]]
        def overlap(d): d["clips"][0]["left"] = [[0., .5], [.4, .6]]
        def length(d): d["clips"][1]["durationSec"] = .671
        def stride(d): d["clips"][1]["strideCm"] = 200.
        def repeat(d): d["clips"].append(d["clips"][0])
        for change in (version, window, overlap, length, stride, repeat):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                self.read(change)

    def test_sessions(self):
        self.assertEqual(clips.plan(""), [["import"], ["verify"]])
        self.assertEqual(clips.plan("verify"), [["verify"]])
        with self.assertRaises(SystemExit):
            clips.plan("export")

    def test_only_some_clips_can_be_imported(self):
        rows = clips.load_facts()
        self.assertEqual(clips.chosen(rows), rows)
        self.assertEqual([c["name"] for c in clips.chosen(rows, "Land,Jog")], ["Jog", "Land"])
        with self.assertRaises(SystemExit):
            clips.chosen(rows, "Land,Dance")

    def test_turn_error_ignores_the_axis_convention(self):
        """A joint may rest any way round. Only its turn away from rest counts."""
        half = math.sqrt(.5)
        turn, rest = (0., 0., half, half), (half, 0., 0., half)
        self.assertAlmostEqual(clips.turn_error(clips.times(turn, rest), rest, turn), 0., places=5)
        self.assertAlmostEqual(clips.turn_error(tuple(-k for k in clips.times(turn, rest)), rest, turn), 0., places=5)
        self.assertAlmostEqual(clips.turn_error(rest, rest, turn), 90., places=5)

    def test_turn_error_sees_axes_that_differ_from_the_mesh(self):
        """The fault of the first import: right places, joint axes swapped round, 120 degrees off."""
        swapped, turn = (.5, .5, .5, .5), (0., math.sin(.2), 0., math.cos(.2))
        self.assertAlmostEqual(clips.turn_error(clips.times(turn, swapped), (0., 0., 0., 1.), turn), 120., places=4)

    def test_wanted_joints_cover_every_joint_with_rotations(self):
        wanted = clips.load_wanted(clips.JOINTS, self.rows)
        self.assertEqual(set(wanted), NAMES)
        def places_only(d): d["Walk"]["0"]["root"] = d["Walk"]["0"]["root"][:3]
        def few_keys(d): d["Walk"] = dict(list(d["Walk"].items())[:2])
        def lost_joint(d): del d["Walk"]["0"]["foot_l"]
        for change in (places_only, few_keys, lost_joint):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as folder:
                data = copy.deepcopy(wanted)
                change(data)
                path = Path(folder) / "joints.json"
                path.write_text(json.dumps({"clips": data}), encoding="utf8")
                with self.assertRaises(ValueError):
                    clips.load_wanted(path, self.rows)

    def test_old_clips_return_when_an_import_fails(self):
        rows = self.rows[:2]
        names = [f"{row['asset']}.uasset" for row in rows]
        for good in (True, False):
            with self.subTest(good=good), tempfile.TemporaryDirectory() as place:
                folder, aside = Path(place) / "clips", Path(place) / "aside"
                folder.mkdir()
                for name in names:
                    (folder / name).write_text("old")

                def run(steps):
                    self.assertEqual((steps, list(folder.iterdir())), (["import"], []))
                    for name in names[:None if good else 1]:
                        (folder / name).write_text("new")
                    return good

                self.assertEqual(clips.replace_clips(rows, run, folder, aside), good)
                self.assertEqual({(folder / name).read_text() for name in names}, {"new" if good else "old"})
                self.assertEqual(list(aside.iterdir()), [])

    def test_an_interrupted_import_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as place:
            (Path(place) / "A_HuaYan_Walk.uasset").write_text("old")
            with self.assertRaises(SystemExit):
                clips.replace_clips(self.rows, lambda steps: True, Path(place) / "none", Path(place))

    def test_waiting_for_clips_in_use(self):
        with tempfile.TemporaryDirectory() as place:
            file = Path(place) / "clip.uasset"
            file.write_text("old")
            clips.wait_until_free([file], 0.)
            with unittest.mock.patch.object(Path, "open", side_effect=PermissionError), self.assertRaises(SystemExit):
                clips.wait_until_free([file], 0., 0.)

    def test_missing_files_are_named(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "A_HuaYan_Walk.fbx").touch()
            absent = clips.missing(self.rows, Path(folder))
        self.assertNotIn("A_HuaYan_Walk", absent)
        self.assertEqual(len(absent), len(NAMES) - 1)


if __name__ == "__main__":
    unittest.main()
