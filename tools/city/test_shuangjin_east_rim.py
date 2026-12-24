"""Exercise the Shuangjin expansion with the real compiler and indexed city rows."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/city"))

import build_layout
import shuangjin_census as census
import shuangjin_v3_census as groups
import shuangjin_v3_specs as specs
from shuangjin_v3_validate import _validate_root_and_pages, validate_layout_files

BUILDINGS = "ShuangjinBuildings.json"
DOORS = "ShuangjinDoors.json"


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def page_errors(files):
    errors = []
    _validate_root_and_pages(files, errors)
    return "\n".join(errors)


def edit_page(files, kind, mutate):
    """Re-sign a bad page so a SHA mismatch cannot mask the semantic rejection."""
    root_name = DOORS if kind == "Doors" else BUILDINGS
    root = json.loads(files[root_name])
    desc = next(p for p in root["parts"] if p["kind"] == kind and p["district"] == 3)
    name = f"SJ_{kind}_D3_{desc['page']:02}.json"
    page = json.loads(files[name])
    mutate(page["rows"])
    blob = encode(page)
    desc.update(count=len(page["rows"]), sha256=hashlib.sha256(blob).hexdigest())
    return {**files, root_name: encode(root), name: blob}


class EastRimCensus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build_layout.generate_layout_files(ROOT)

    def test_release_matches_real_pages(self):
        self.assertEqual(validate_layout_files(self.files, ROOT), [])
        for name, data in self.files.items():
            self.assertEqual(data, (ROOT / "Content/Data" / name).read_bytes(), name)
        self.assertEqual({k for k in self.files if k.startswith("SJ_")},
                         {p.name for p in (ROOT / "Content/Data").glob("SJ_*.json")})
        self.assertEqual(len(self.files), 55)
        self.assertLessEqual(max(map(len, self.files.values())), specs.MAX_FILE_BYTES)
        self.assertEqual(json.loads(self.files[BUILDINGS])["modularRoomCount"], 843)
        self.assertEqual(json.loads(self.files[DOORS])["doorCount"], 439)

    def test_floor_and_exact_census_are_independent(self):
        self.assertFalse(census.count_errors(census.MINIMUM, census.MINIMUM))
        self.assertFalse(census.count_errors(census.EXPECTED))
        self.assertIn("D3 Standing: expected 65, got 60", census.count_errors(census.MINIMUM))
        for kind in census.MINIMUM:
            with self.subTest(kind=kind):
                values = list(census.EXPECTED[kind])
                values[2] += 1
                extra = {**census.EXPECTED, kind: values}
                self.assertTrue(census.count_errors(extra))
                self.assertFalse(census.count_errors(extra, extra))
                # Shift D4's additions and one required row across the boundary.
                # The total stays exact while D4 drops below its fixed floor.
                shifted = values[3] - census.MINIMUM[kind][3]
                values[2] += shifted
                values[3] -= shifted + 1
                self.assertEqual(sum(values), census.TOTALS[kind])
                errors = census.count_errors(extra, extra)
                self.assertTrue(any(f"D4 {kind}" in e and "below minimum" in e for e in errors))
                short = list(census.MINIMUM[kind])
                short[2] -= 1
                deficit = {**census.MINIMUM, kind: short}
                self.assertTrue(any(f"City {kind} below minimum" in e
                                    for e in census.count_errors(deficit, deficit)))

    def test_hash_page_identity_and_capacity(self):
        name = "SJ_Lots_D3_01.json"
        self.assertIn("SHA-256 mismatch", page_errors({**self.files, name: self.files[name] + b" "}))
        too_large = self.files[name].ljust(specs.MAX_FILE_BYTES + 1, b" ")
        self.assertIn("exceeds 65536 bytes", page_errors({**self.files, name: too_large}))
        self.assertIn("Unindexed SJ", page_errors({**self.files, "SJ_Lots_D3_32.json": self.files[name]}))
        root = json.loads(self.files[BUILDINGS])
        root["parts"].append(root["parts"][0])
        self.assertIn("Duplicate or invalid page", page_errors({**self.files, BUILDINGS: encode(root)}))
        root["parts"] *= 1 + specs.MAX_TOTAL_PAGES // len(root["parts"])
        self.assertIn("exceeds 384", page_errors({**self.files, BUILDINGS: encode(root)}))

        def overfill(rows):
            rows.extend([rows[0]] * (specs.MAX_ROWS_PER_PAGE + 1 - len(rows)))

        self.assertIn("Row count violation", page_errors(edit_page(self.files, "Spaces", overfill)))

    def test_incorrect_summaries_and_reassigned_rows(self):
        for name, field in ((BUILDINGS, "modularRoomCount"), (BUILDINGS, "standingBuildingCount"),
                            (BUILDINGS, "openStorefrontCount"), (DOORS, "doorCount")):
            with self.subTest(field=field):
                root = json.loads(self.files[name])
                root[field] -= 1
                self.assertIn(f"{field} does not match", page_errors({**self.files, name: encode(root)}))

        for kind, field, value, issue in (
            ("Spaces", "buildingId", "BLD_D4_001", "out-of-district building"),
            ("Doors", "to", "BLD_D3_059_Sp_01", "does not connect rooms"),
            ("Cover", "ownerId", "BLD_D3_063", "needs one cover"),
        ):
            with self.subTest(kind=kind):
                changed = edit_page(self.files, kind, lambda rows: rows[0].update({field: value}))
                self.assertIn(issue, page_errors(changed))
                self.assertNotIn("SHA-256 mismatch", page_errors(changed))
        repeated = edit_page(self.files, "Doors", lambda rows: rows[1].update(doorId=rows[0]["doorId"]))
        self.assertIn("Duplicate city ID", page_errors(repeated))

    def test_rebuild_without_one_unprotected_addition(self):
        # Retire the small courier office in memory. Its kit is shared with
        # earlier sites. Only its lot, room, entry, cover and air return go.
        district = specs.DISTRICTS[2]
        source = tuple(b for b in build_layout.EAST_RIM_BUILDINGS if b["id"] != "BLD_D3_062")
        changed = {"Standing", "Lots", "Spaces", "Doors", "Cover"}
        adjusted = {
            kind: tuple(n - 1 if i == 2 and kind in changed else n for i, n in enumerate(data))
            for kind, data in census.EXPECTED.items()
        }
        totals = {kind: sum(ns) for kind, ns in adjusted.items()}
        with patch.object(build_layout, "EAST_RIM_BUILDINGS", source), patch.dict(
            district, additiveModular=district["additiveModular"] - 1
        ):
            reduced = build_layout.generate_layout_files(ROOT)
            self.assertIn("D3 Standing: expected 65, got 64", page_errors(reduced))
            with (
                patch.dict(census.EXPECTED, adjusted),
                patch.dict(census.TOTALS, totals),
                patch.dict(groups.EXPECTED, groups.expected_groups()),
            ):
                self.assertEqual(validate_layout_files(reduced, ROOT), [])
        self.assertEqual(census.TOTALS["Standing"], 459)
        self.assertEqual(reduced.keys(), self.files.keys())
        affected = {"Lots", "Spaces", "Doors", "Links", "Cover"}
        for name, raw in reduced.items():
            if name in (BUILDINGS, DOORS):
                continue
            if raw == self.files[name]:
                continue
            page = json.loads(raw)
            self.assertEqual(page["district"], 3)
            affected.remove(page["kind"])
            before = json.loads(self.files[name])["rows"]
            wanted = [r for r in before if r.get("buildingId", r.get("ownerId", r.get("id"))) != "BLD_D3_062"]
            self.assertEqual(len(wanted), len(before) - 1)
            self.assertEqual(page["rows"], wanted)
        self.assertFalse(affected)

    def test_runtime_mirrors(self):
        core = (ROOT / "Source/MurimCore/Public/MurimCityV3Validator.h").read_text(encoding="utf8")
        game = (ROOT / "Source/MurimGame/Public/Core/MurimConstants.h").read_text(encoding="utf8")
        for field, label in (("Standing", "StandingBuildings"), ("Lots", "TotalLots"), ("Spaces", "Rooms"),
                             ("Fronts", "OpenStorefronts"), ("Doors", "WorkingDoors"), ("Cover", "CoverBoxes")):
            by_district = "Standing" if field == "Standing" else label
            with self.subTest(field=field):
                for prefix, table in (("Min", census.MINIMUM), ("Expected", census.EXPECTED)):
                    self.assertRegex(core, rf"\b{prefix}{label}\s*=\s*{sum(table[field])};")
                    found = re.search(rf"\b{prefix}{by_district}ByDistrict\[DistrictCount\]\s*=\s*{{([^}}]+)}};", core)
                    self.assertIsNotNone(found)
                    self.assertEqual(tuple(map(int, found[1].split(","))), table[field])
                if field not in ("Spaces", "Lots"):
                    self.assertRegex(game, rf"\bExpected{label}\s*=\s*{census.TOTALS[field]};")


if __name__ == "__main__":
    unittest.main()
