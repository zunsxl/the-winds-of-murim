#!/usr/bin/env python3
"""The walk starts over the right shoulder, whatever the run before it saved."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verification_playtest as vp  # noqa: E402

SECTION = "[/Script/MurimGame.MurimUserSettings]"
RIGHT, LEFT = "bHeroLeftShoulder=False", "bHeroLeftShoulder=True"
HERO = {"startFeetCm": [-17700.0, -3400.0, 200.0], "startYawDeg": -26.0,
        "walkSpeedCmPerSec": 140.0, "jogSpeedCmPerSec": 380.0, "sprintSpeedCmPerSec": 590.0}
PASSED = f"LogInit: Build\nLogLoad: Load map complete {vp.GAME_MAP}\nLogMurimGame: Display: {vp.SCRIPT_PASS}\n"
CRASHED = f"LogInit: Build\nLogLoad: Load map complete {vp.GAME_MAP}\nLogWindows: Error: Fatal error!\n"


class WalkSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout = Path(folder.name) / "checkout"
        self.settings = self.checkout / "Saved/Playtest/verification_walk.ini"
        self.write(self.checkout / "Content/Data/HeroMovement.json", json.dumps(HERO))
        self.write(self.checkout / "Content/Data/HeroCamera.json", json.dumps({"mouseDegPerCount": 0.14}))
        self.game = vp.Game(self.checkout, Path(folder.name) / "out", "epic", vp.Clock(1))

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def walk(self, *logs: str) -> list[list[str]]:
        """The settings that each launch finds. Every launch then stops after the swap, so it saves the left side."""
        found: list[list[str]] = []
        queue = list(logs)

        def run(_name: str, command: list[str]) -> tuple[int, str]:
            self.assertIn("-MurimPlaytestIni=Saved/Playtest/verification_walk.ini", json.loads(command[command.index("-c") + 2]))
            found.append(self.settings.read_text(encoding="utf-8").splitlines())
            self.write(self.settings, "\n".join(found[-1]).replace(RIGHT, LEFT) + "\n")
            log = queue.pop(0)
            self.write(self.checkout / vp.GAME_LOGS / "walk.log", log)
            return (0 if log == PASSED else 3), ""

        with mock.patch.object(self.game, "run", run), mock.patch.object(vp, "_collect_walk", return_value=([], [], {})):
            vp.play_walk(self.game)
        self.assertEqual(queue, [])
        return found

    def test_a_first_run_names_the_side(self) -> None:
        self.assertEqual(self.walk(PASSED), [[SECTION, RIGHT]])

    def test_a_saved_left_side_is_reset_and_the_rest_is_kept(self) -> None:
        self.write(self.settings, "\n".join(["[Other]", "A=1", SECTION, "HeroFovDeg=75.0", LEFT]) + "\n")
        self.assertEqual(self.walk(PASSED), [["[Other]", "A=1", SECTION, RIGHT, "HeroFovDeg=75.0"]])

    def test_a_retry_starts_on_the_right_again(self) -> None:
        self.write(self.settings, f"{SECTION}\n{LEFT}\n")
        self.assertEqual(self.walk(CRASHED, PASSED), [[SECTION, RIGHT]] * 2)


if __name__ == "__main__":
    unittest.main()
