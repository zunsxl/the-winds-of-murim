"""The table check run alone must tell its caller about faults."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import tables


class TableCheck(unittest.TestCase):
    def test_cone_requires_one_positive_intensity_and_extent(self):
        base = dict(kind="Window", cone=[12, -24, 36], radius=210, kelvin=8200)
        for values in ({}, {"diffuse": False}, {"diffuse": -1}, {"lumens": float("inf")},
                       {"diffuse": .25, "lumens": 3}, {"lumens": 3, "radius": 0},
                       {"diffuse": .25, "kind": "Room"}, {"lumens": 3, "cone": [True, -45, 45]}):
            self.assertIsNotNone(tables.cone_fault(base | values), values)

    def test_window_requires_a_finite_inward_cone_and_point_lamps_still_work(self):
        lamp = dict(kind="Room", at=[0, 0, 200], radius=350, lumens=100, kelvin=3000)
        window = dict(lamp, kind="Window", kelvin=9000)
        bounce = dict(kind="Window", at=[100, 0, 195], radius=210, diffuse=.25, kelvin=8200, cone=[180, -23, 78])
        valid = [lamp, dict(window, cone=[-180, -45, 80]), bounce]
        invalid = [window, dict(lamp, cone=[0, 0, 30])]
        invalid += [dict(window, cone=cone) for cone in (
            [15, -40], [15, -40, 30, 0], [None, -40, 30], [0, float("nan"), 30],
            [-181, -40, 30], [181, -40, 30], [0, -90, 30], [0, 1, 30], [0, -40, 0], [0, -40, 81],
        )]
        with tempfile.TemporaryDirectory() as tmp, patch.object(tables, "STAGE", Path(tmp)):
            path = Path(tmp) / "Placements" / "lights_interiors.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"rows": valid + invalid}), encoding="utf-8")
            rows, problems = tables.read()
        self.assertEqual(rows["lights"], [dict(row, table=path.stem, group="") for row in valid])
        self.assertEqual(problems, [f"{path.name}[{i}]: invalid inward light cone"
                                    for i in range(len(valid), len(valid) + len(invalid))])

    def test_faults_reach_the_exit_code(self):
        for faults, code in (([], 0), (["houses.json[3]: no manifest row for SM_Gone"], 1)):
            with patch.object(tables, "read", return_value=({"mesh": []}, faults)), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(tables.main(), code)
            self.assertIn(faults[0].split(": ")[1] if faults else "no problems", out.getvalue())


if __name__ == "__main__":
    unittest.main()
