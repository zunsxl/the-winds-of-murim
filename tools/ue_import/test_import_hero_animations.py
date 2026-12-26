"""Check the hero clip importer and the published clip facts without launching an editor."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import import_hero_animations as clips

NAMES = {"Walk", "Jog", "Sprint", "StairUpWalk", "StairDownWalk", "StairUpJog", "StairDownJog", "StairUpSprint", "StairDownSprint",
         "Idle", "IdleShift", "JogStart", "SprintStart", "JogStopL", "JogStopR", "SprintStopL", "SprintStopR", "PivotL", "PivotR",
         "TurnL90", "TurnR90", "TurnL180", "TurnR180", "JumpRise", "JumpRiseStand", "Fall", "Land"}
GAITS = {"Walk": (140., 1.9), "Jog": (380., 3.), "Sprint": (590., 3.75)}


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
        for name in ("JumpRise", "JumpRiseStand", "Fall"):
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

    def test_missing_files_are_named(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "A_HuaYan_Walk.fbx").touch()
            absent = clips.missing(self.rows, Path(folder))
        self.assertNotIn("A_HuaYan_Walk", absent)
        self.assertEqual(len(absent), len(NAMES) - 1)


if __name__ == "__main__":
    unittest.main()
