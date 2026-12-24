"""District minimums, issued totals and per-building identity on the real v3 pages."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_layout
import shuangjin_census as census_data
import shuangjin_v3_census as page_census
import shuangjin_v3_specs as sp
import shuangjin_v3_validate as check


DATA = Path(__file__).resolve().parents[2] / "Content/Data"
BUILDINGS, DOORS = "ShuangjinBuildings.json", "ShuangjinDoors.json"


def encoded(row):
    return json.dumps(row, separators=(",", ":")).encode()


def census(table):
    return {d: Counter({k: v[d-1] for k, v in table.items()}) for d in range(1, 7)}


def compare(actual, expected):
    errors = []
    check._check_census(actual, errors, expected=expected)
    return errors


class CityCensus(unittest.TestCase):
    def test_minimum_and_active_census_are_separate(self):
        floor, issue = sp.DISTRICT_MINIMUMS, sp.DISTRICT_CENSUS
        self.assertEqual(compare(census(floor), floor), [])
        self.assertEqual(compare(census(issue), issue), [])
        for key, before, after in (
                ("Standing", 440, 463), ("Lots", 445, 468), ("Spaces", 844, 877),
                ("Doors", 426, 441), ("Fronts", 173, 186), ("Ground", 80, 82),
                ("Cover", 488, 511), ("Stalls", 290, 290), ("Scenes", 250, 250),
                ("Connectives", 131, 131)):
            with self.subTest(category=key):
                self.assertEqual((sum(floor[key]), sum(issue[key])), (before, after))
                low = census(floor)
                low[6][key] -= 1
                self.assertIn(f"City {key} below minimum {before}", compare(low, floor))
                # Rebalancing another district masks the deficit in a city-only check.
                low[5][key] += 1
                errors = compare(low, floor)
                self.assertIn(f"D6 {key} below minimum {floor[key][-1]}", errors)
                self.assertFalse(any("citywide" in e for e in errors))
                unreported = census(issue)
                unreported[6][key] += 1
                self.assertIn(f"Expected {after} {key} citywide, got {after+1}", compare(unreported, issue))

    def test_removing_a_surplus_open_bay_requires_a_new_census(self):
        update = dict(sp.DISTRICT_CENSUS)
        actual = census(update)
        for key in ("Standing", "Lots", "Spaces", "Fronts", "Cover"):
            actual[6][key] -= 1
            update[key] = (*update[key][:-1], actual[6][key])
        self.assertTrue(compare(actual, sp.DISTRICT_CENSUS))
        self.assertEqual(compare(actual, update), [])
        # An open shop did not add a door. Removing one would be a separate change.
        actual[6]["Doors"] -= 1
        self.assertTrue(compare(actual, update))

    def test_recompile_without_new_incense_shop(self):
        """Removing a surplus shop retires every dependent row and leaves the doors intact."""
        sites = tuple(row for row in sp.V0218C_D6_BUILDINGS if row["id"] != "BLD_D6_037")
        update = dict(sp.DISTRICT_CENSUS)
        for kind in ("Standing", "Lots", "Spaces", "Fronts", "Cover"):
            update[kind] = (*update[kind][:-1], update[kind][-1] - 1)
        with patch.object(sp, "V0218C_D6_BUILDINGS", sites), patch.dict(
                sp.DISTRICTS[5], additiveModular=17, openStorefronts=13, additiveOpenStorefronts=7):
            fewer = build_layout.generate_layout_files()
            self.assertIn("D6 expected 38 Standing, got 37", self.errors(fewer))
            expected = {"GroundLinks" if k == "Ground" else k: v for k, v in update.items()}
            with patch.object(sp, "DISTRICT_CENSUS", update), patch.dict(
                    census_data.EXPECTED, expected), patch.dict(
                    census_data.TOTALS, {k: sum(v) for k, v in expected.items()}), patch.dict(
                    page_census.EXPECTED, page_census.expected_groups()):
                self.assertEqual(check.validate_layout_files(fewer), [])
                self.assertEqual(fewer, build_layout.generate_layout_files())
        self.assertEqual({name for name in self.files if fewer[name] != self.files[name]}, {
            BUILDINGS, "SJ_Lots_D6_01.json", "SJ_Spaces_D6_01.json",
            "SJ_Cover_D6_01.json", "SJ_Links_D6_01.json",
        })
        self.assertFalse(any(b"BLD_D6_037" in data for data in fewer.values()))
        self.assertEqual(self.files, build_layout.generate_layout_files())

    @classmethod
    def setUpClass(cls):
        cls.files = {p.name: p.read_bytes() for p in DATA.glob("SJ_*.json")}
        for name in (BUILDINGS, DOORS, "ShuangjinMotion.json"):
            cls.files[name] = (DATA / name).read_bytes()

    def replace(self, kind, edit, *, district=6):
        """Change one authenticated page. Keep its index valid to exercise the semantic checks."""
        path = DOORS if kind == "Doors" else BUILDINGS
        index = json.loads(self.files[path])
        desc = next(p for p in index["parts"]
                    if (p["kind"], p["district"], p["page"]) == (kind, district, 1))
        name = f"SJ_{kind}_D{district}_01.json"
        page = json.loads(self.files[name])
        edit(page["rows"])
        raw = encoded(page)
        desc.update(count=len(page["rows"]), sha256=hashlib.sha256(raw).hexdigest())
        return {**self.files, path: encoded(index), name: raw}

    def errors(self, files):
        errors = []
        check._validate_root_and_pages(files, errors)
        return "\n".join(errors)

    def test_indexes_and_capacity(self):
        self.assertEqual(self.errors(self.files), "")
        for name, key in ((BUILDINGS, "standingBuildingCount"), (BUILDINGS, "modularRoomCount"),
                          (BUILDINGS, "openStorefrontCount"), (DOORS, "doorCount")):
            with self.subTest(field=key):
                index = json.loads(self.files[name])
                index[key] -= 1
                self.assertIn(key, self.errors({**self.files, name: encoded(index)}))
        page = "SJ_Lots_D6_01.json"
        self.assertIn("SHA-256 mismatch", self.errors({**self.files, page: self.files[page] + b" "}))
        oversized = self.files[page].ljust(sp.MAX_FILE_BYTES + 1)
        self.assertIn(f"exceeds {sp.MAX_FILE_BYTES} bytes", self.errors({**self.files, page: oversized}))
        overflow = self.replace("Lots", lambda rows: rows.extend([rows[0]] * (sp.MAX_ROWS_PER_PAGE+1-len(rows))))
        self.assertIn("Row count violation", self.errors(overflow))
        index = json.loads(self.files[BUILDINGS])
        index["parts"].append(index["parts"][0])
        self.assertIn("Duplicate or invalid page", self.errors({**self.files, BUILDINGS: encoded(index)}))
        self.assertIn("Unindexed", self.errors({**self.files, "SJ_Lots_D6_02.json": self.files[page]}))

    def test_page_bounds_and_root_ownership(self):
        buildings, doors = (json.loads(self.files[name]) for name in (BUILDINGS, DOORS))
        buildings["parts"].append(doors["parts"].pop())
        moved = {**self.files, BUILDINGS: encoded(buildings), DOORS: encoded(doors)}
        self.assertIn("invalid page SJ_Doors", self.errors(moved))
        for number in (0, 33):
            index = json.loads(self.files[DOORS])
            index["parts"][0]["page"] = number
            self.assertIn("invalid page SJ_Doors", self.errors({**self.files, DOORS: encoded(index)}))

    def test_unrelated_lot_cannot_supply_a_missing_child(self):
        for kind, key, change, reason in (
                ("Lots", "BLD_D6_035", {"id": "BLD_D6_034"}, "Duplicate city ID"),
                ("Lots", "BLD_D6_037", {"streetLinkId": "LNK_Air_BLD_D6_035"}, "ground route"),
                ("Spaces", "BLD_D6_034_Sp_01", {"buildingId": "BLD_D6_035"}, "occupied floor"),
                ("Spaces", "BLD_D6_037_Sp_01", {"hasOpenFrontCounter": False}, "ground counter"),
                ("Doors", "BLD_D6_035_Door_01", {"to": "BLD_D6_036_Sp_01"}, "foreign room"),
                ("Doors", "BLD_D6_036_Door_01", {"buildingId": "BLD_D6_035"}, "ground entry"),
                ("Cover", "COV_BLD_D6_034", {"ownerId": "BLD_D6_037"}, "roof cover"),
                ("Links", "LNK_Air_BLD_D6_036", {"from": "BLD_D6_035_Sp_01"}, "air link")):
            with self.subTest(record=key):
                def swap(rows):
                    row = next(r for r in rows if r.get("id", r.get("doorId")) == key)
                    row.update(change)
                errors = self.errors(self.replace(kind, swap))
                self.assertIn(reason, errors)
                self.assertNotIn("SHA-256 mismatch", errors)
                self.assertNotIn("citywide", errors)


if __name__ == "__main__":
    unittest.main()
