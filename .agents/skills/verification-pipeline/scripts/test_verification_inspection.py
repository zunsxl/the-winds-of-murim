#!/usr/bin/env python3
"""When a play may trust the last inspection of the city map."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verification_playtest as vp  # noqa: E402

TABLE = "Staging/Crossings/Placements/market.json"


class InspectMapTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout = Path(folder.name) / "checkout"
        self.write(TABLE, '{"rows": [1, 2]}')
        self.write("Staging/Crossings/Manifest/market.json", '{"meshes": []}')
        self.write(f"{vp.ENGINE}/inspect_map.py", "PLACE_CM = 1.0\n")
        self.game = vp.Game(self.checkout, Path(folder.name) / "out", "epic", vp.Clock(1))
        self.inspection_exit = 0

    def write(self, name: str, text: str) -> None:
        path = self.checkout / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def steps(self) -> list[str]:
        """The steps of one inspection. The engine's stamp always matches, as one from another checkout would."""
        ran: list[str] = []

        def run(name: str, _command: list[str]) -> tuple[int, str]:
            ran.append(name)
            return (0 if name == "inspected" else self.inspection_exit), ""

        with mock.patch.object(self.game, "run", run), mock.patch.object(self.game, "keep_log", return_value="LogInit"):
            self.refused = vp.inspect_map(self.game)
        return ran

    def test_a_stamp_from_another_checkout_is_not_enough(self) -> None:
        self.assertEqual(self.steps(), ["inspect"])
        self.assertEqual(self.refused, [])

    def test_a_pass_is_reused_while_nothing_changed(self) -> None:
        self.steps()
        self.assertEqual(self.steps(), ["inspected"])

    def test_changed_inputs_are_inspected_again(self) -> None:
        for name in (TABLE, "Staging/Crossings/Manifest/market.json", f"{vp.ENGINE}/inspect_map.py",
                     "Staging/Crossings/Placements/added.json"):
            with self.subTest(name):
                self.steps()
                self.write(name, "changed")
                self.assertEqual(self.steps(), ["inspect"])

    def test_a_refused_map_is_inspected_again(self) -> None:
        self.steps()
        self.write(TABLE, '{"rows": [1]}')
        self.inspection_exit = 1
        for _ in range(2):
            self.assertEqual(self.steps(), ["inspect"])
            self.assertEqual([found["check"] for found in self.refused], ["PT-MAP"])


if __name__ == "__main__":
    unittest.main()
