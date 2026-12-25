"""Check additive wharf and cartway lots and the city’s two censuses."""
import hashlib
import json
import re
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_v3_census as census
import shuangjin_v3_geom as geom
import shuangjin_v3_validate as validate


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Content/Data"
BUILDINGS = "ShuangjinBuildings.json"
DOORS = "ShuangjinDoors.json"
ADDITIONS = ("BLD_D2_102", "BLD_D2_103", "BLD_D2_104")


def change_page(files, kind, action, district=2):
    """Reissue the matching descriptor so a stale page hash cannot mask a failure."""
    key = DOORS if kind == "Doors" else BUILDINGS
    heading = json.loads(files[key])
    name = f"SJ_{kind}_D{district}_01.json"
    page = json.loads(files[name])
    action(page["rows"])
    files[name] = geom.serialize_json(page)
    desc, = (d for d in heading["parts"] if (d["kind"], d["district"], d["page"]) == (kind, district, 1))
    desc.update(count=len(page["rows"]), sha256=hashlib.sha256(files[name]).hexdigest())
    files[key] = geom.serialize_json(heading)


def issues(files):
    errors = []
    validate._validate_root_and_pages(files, errors)
    return errors


class CartwayGrowth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = [*DATA.glob("SJ_*.json"), DATA / BUILDINGS, DATA / DOORS, DATA / "ShuangjinMotion.json"]
        cls.files = {p.name: p.read_bytes() for p in names}

    def test_approved_floors_and_exact_build_are_separate(self):
        self.assertEqual(census.CITY_FLOORS, {
            "Standing": 440, "Lots": 445, "Spaces": 844, "Doors": 426, "Fronts": 173,
            "Ground": 80, "Connectives": 131, "Stalls": 290, "Scenes": 250, "Cover": 488, "Berths": 84,
        })
        for name, floor in census.FLOORS.items():
            exact = census.EXPECTED[name]
            self.assertFalse(census.quantity_errors(name, floor, floor))
            self.assertFalse(census.quantity_errors(name, exact, exact))
            below = list(floor)
            below[0] -= 1
            self.assertTrue(any("City" in e for e in census.quantity_errors(name, below, below)))
            below[1] += 1
            self.assertIn(f"D1 {name} below floor {floor[0]}", census.quantity_errors(name, below, below))
            surplus = list(exact)
            surplus[1] += 1
            self.assertTrue(census.quantity_errors(name, surplus, exact))
            self.assertFalse(census.quantity_errors(name, surplus, surplus))
            self.assertFalse(census.quantity_errors(name, exact, exact))

    def test_runtime_census_matches_each_district_and_city_total(self):
        core = (ROOT / "Source/MurimCore/Public/MurimCityV3Validator.h").read_text(encoding="utf8")
        game = (ROOT / "Source/MurimGame/Public/Core/MurimConstants.h").read_text(encoding="utf8")
        names = {"Lots": "TotalLots", "Spaces": "Rooms", "Doors": "WorkingDoors", "Fronts": "OpenStorefronts",
                 "Ground": "GroundLinks", "Cover": "CoverBoxes"}
        for prefix, table in (("Min", census.FLOORS), ("Expected", census.EXPECTED)):
            for key in census.FLOORS:
                field = prefix + names.get(key, key)
                total = field + "Buildings" if key == "Standing" else field
                expected = table[key]
                self.assertRegex(core, rf"\b{total}\s*=\s*{sum(expected)};")
                district = re.search(rf"\b{field}ByDistrict\[DistrictCount\]\s*=\s*\{{([^}}]+)\}};", core)
                self.assertIsNotNone(district, field)
                self.assertEqual(tuple(map(int, district[1].split(","))), expected, field)
                if prefix == "Expected" and key not in ("Lots", "Spaces", "Ground"):
                    self.assertRegex(game, rf"\b{total}\s*=\s*{sum(expected)};")
        self.assertRegex(game, rf"\bExpectedBerths\s*=\s*{sum(census.EXPECTED['Berths'])};")

    def test_wharf_and_cartway_relationships_and_restored_previous_issues(self):
        self.assertEqual(issues(self.files), [])
        wharf = {f"BLD_D1_{n:03d}" for n in range(66, 71)}
        prior = self.files.copy()
        self.restore_pre_wharf_lanes(prior)
        for kind, keys in {
            "Lots": wharf,
            "Links": {"LNK_Air_" + bid for bid in wharf} | {"LNK_D1_KeelLane", "LNK_D1_LoftCross"},
            "Cover": {"COV_" + bid for bid in wharf},
            "Doors": {"BLD_D1_068_UpperDoor_01", "BLD_D1_069_Door_01"},
            "Spaces": {bid + "_Sp_01" for bid in wharf} | {"BLD_D1_068_Sp_02"},
        }.items():
            def remove_wharf(rows):
                field = "doorId" if kind == "Doors" else "id"
                self.assertTrue(keys <= {row[field] for row in rows})
                rows[:] = [row for row in rows if row[field] not in keys]
            change_page(prior, kind, remove_wharf, district=1)
        # First present the former pages under today's totals. This reaches
        # the district reconciliation before the stale-root checks below.
        errors = " ".join(issues(prior))
        self.assertNotIn("below floor", errors)
        for key in ("Standing", "Lots", "Spaces", "Doors", "Fronts", "Cover", "Ground", "Air"):
            self.assertIn(f"D1 {key} ", errors)
        # Undo the hill stair move and crest lift before reproducing the old root hashes.
        def restore_connectives(rows):
            by_id = {row["id"]: row for row in rows}
            by_id["CONN_D5_043"].update(centerCm=[18620, -16900, 1679], yawDeg=94)
            by_id["CONN_D5_083"]["centerCm"][2] -= 201

        def restore_cover(rows):
            cover = next(row for row in rows if row["ownerId"] == "CONN_D5_083")
            for index in (2, 5):
                cover["boxCm"][index] -= 201

        change_page(prior, "Connectives", restore_connectives, district=5)
        change_page(prior, "Cover", restore_cover, district=5)
        # The historical roots predate the east rim, lantern court and shrine crest.
        # Strip only their issued rows, preserving all other IDs and page order.
        for district, numbers, rooms, doors in (
            (3, range(59, 64), 8, 4), (4, range(65, 71), 11, 5), (6, range(34, 38), 4, 2),
        ):
            additions = {f"BLD_D{district}_{n:03d}" for n in numbers}
            for kind, field, count in (
                ("Lots", "id", len(additions)), ("Links", "ownerId", len(additions)),
                ("Cover", "ownerId", len(additions)), ("Spaces", "buildingId", rooms),
                ("Doors", "buildingId", doors),
            ):
                def remove_additions(rows):
                    before = len(rows)
                    rows[:] = [r for r in rows if r[field] not in additions]
                    self.assertEqual(before - len(rows), count)
                change_page(prior, kind, remove_additions, district=district)
        for name, counts, sha in (
            (BUILDINGS, dict(standingBuildingCount=443, openStorefrontCount=175, modularRoomCount=818),
             "84c4d6a1318d6ea79c4ddf65b76e293a3c8873d813d79aba17e0691b83d37771"),
            (DOORS, dict(doorCount=428), "a91db97caa8d3b203e98edd68085a690782cb48057d9b746e9e6fde51f522b89"),
        ):
            original = dict(json.loads(prior[name]), **counts)
            prior[name] = geom.serialize_json(original)
            self.assertEqual(hashlib.sha256(prior[name]).hexdigest(), sha)
        self.assertIn("standingBuildingCount", " ".join(issues(prior)))
        expected = {
            "Lots": set(ADDITIONS),
            "Links": {"LNK_Air_" + bid for bid in ADDITIONS},
            "Cover": {"COV_" + bid for bid in ADDITIONS},
            "Doors": {"BLD_D2_103_UpperDoor_01", "BLD_D2_104_Door_01"},
            "Spaces": {bid + "_Sp_01" for bid in ADDITIONS} | {"BLD_D2_103_Sp_02"},
        }
        for kind, keys in expected.items():
            def remove(rows):
                field = "doorId" if kind == "Doors" else "id"
                self.assertTrue(keys <= {row[field] for row in rows})
                rows[:] = [row for row in rows if row[field] not in keys]
            change_page(prior, kind, remove)
        for name, counts, sha in (
            (BUILDINGS, dict(standingBuildingCount=440, openStorefrontCount=173, modularRoomCount=814),
             "57cac45ad39e13a1c34131e1dae8ae7058cac0ee5e696f583e8b55693d385c5b"),
            (DOORS, dict(doorCount=426), "d888ff6659d7d1d7c3017f961893bec5a1882dd7246c7182993820753e34019f"),
        ):
            original = dict(json.loads(prior[name]), **counts)
            self.assertEqual(hashlib.sha256(geom.serialize_json(original)).hexdigest(), sha)
        self.assertTrue(issues(prior))

    def restore_pre_wharf_lanes(self, prior):
        """Recombine split D1 pages, strip the lanes and covered bays and recover both SJ0220 indices."""
        houses = {f"BLD_D1_{n:03d}" for n in range(71, 139)}
        streets = {"LNK_D1_" + lane for lane in
                   ("ShipwrightLane", "RibWalk", "FerryRow", "TallyLane", "ChandlerCross")}
        bays = {"CONN_D1_132", "CONN_D1_133", "CONN_D1_134"}
        for kind, field, removed in (
            ("Lots", "id", 68), ("Spaces", "buildingId", 110), ("Cover", "ownerId", 71),
            ("Connectives", "id", 3),
            ("Doors", "buildingId", 44), ("Links", "ownerId", 73),
        ):
            name = DOORS if kind == "Doors" else BUILDINGS
            root = json.loads(prior[name])
            overflow = [d for d in root["parts"]
                        if d["district"] == 1 and d["kind"] == kind and d["page"] > 1]
            extra = []
            for part in overflow:
                root["parts"].remove(part)
                extra.extend(json.loads(prior.pop(f"SJ_{kind}_D1_{part['page']:02d}.json"))["rows"])
            prior[name] = geom.serialize_json(root)

            def remove(rows):
                rows.extend(extra)
                count = len(rows)
                rows[:] = [r for r in rows if r[field] not in houses | bays and r.get("id") not in streets]
                self.assertEqual(count - len(rows), removed, kind)

            change_page(prior, kind, remove, district=1)
        for name, counts, digest in (
            (BUILDINGS, dict(standingBuildingCount=463, openStorefrontCount=186,
                             modularRoomCount=847, connectiveCount=131),
             "7a7cbfe93de7dfa4b6f3e9ddbcc935cf7d7b76f7ce4a5e41ff02efe7113474c7"),
            (DOORS, dict(doorCount=441), "30fa0a512897a5874cec4147652f965e5c2ef1f467197242b07bffa3e1117b3f"),
        ):
            prior[name] = geom.serialize_json(dict(json.loads(prior[name]), **counts))
            self.assertEqual(hashlib.sha256(prior[name]).hexdigest(), digest)

    def test_displaced_records_even_with_correct_totals_and_hashes(self):
        def replace(rows, bid, **fields):
            row, = (r for r in rows if r.get("id", r.get("doorId")) == bid)
            row.update(fields)
        for kind, key, delta, error in (
            ("Lots", "BLD_D2_104", dict(id="BLD_D2_102"), "Duplicate city ID"),
            ("Lots", "BLD_D2_104", dict(districtId="D1_TwinFordWharves"), "wrong district"),
            ("Spaces", "BLD_D2_103_Sp_02", dict(floor=0), "Repeated or missing floor"),
            ("Spaces", "BLD_D2_102_Sp_01", dict(hasOpenFrontCounter=False), "counters"),
            ("Cover", "COV_BLD_D2_102", dict(ownerId="BLD_D2_104"), "shelter"),
            ("Doors", "BLD_D2_103_UpperDoor_01", dict(to="BLD_D2_104_Sp_01"), "doorway ownership"),
            ("Links", "LNK_Air_BLD_D2_103", dict(ownerId="BLD_D2_102"), "air return"),
        ):
            with self.subTest(key=key):
                mutated = self.files.copy()
                change_page(mutated, kind, lambda rows: replace(rows, key, **delta))
                self.assertIn(error, " ".join(issues(mutated)))

    def test_missing_surplus_stale_summaries_and_capacity(self):
        # Rehearse a second issue without the tailor. It still clears every
        # quantity floor but must fail the current exact census in five tables.
        reduced = self.files.copy()
        for kind, key in (("Lots", "BLD_D2_104"), ("Spaces", "BLD_D2_104_Sp_01"), ("Cover", "COV_BLD_D2_104"),
                          ("Links", "LNK_Air_BLD_D2_104"), ("Doors", "BLD_D2_104_Door_01")):
            change_page(reduced, kind, lambda rows: rows.remove(next(r for r in rows if key in r.values())))
        errs = " ".join(issues(reduced))
        self.assertNotIn("below floor", errs)
        for table in ("Standing", "Lots", "Spaces", "Cover", "Air", "Doors"):
            self.assertIn(f"D2 {table} ", errs)
        for name, field in ((BUILDINGS, "standingBuildingCount"), (BUILDINGS, "modularRoomCount"), (DOORS, "doorCount")):
            stale = self.files.copy()
            data = json.loads(stale[name])
            data[field] -= 1
            stale[name] = geom.serialize_json(data)
            self.assertIn(field, " ".join(issues(stale)))
        oversized = self.files.copy()
        oversized[BUILDINGS] = oversized[BUILDINGS].ljust(65537)
        self.assertIn("exceeds 65536", " ".join(issues(oversized)))
        crowded = self.files.copy()
        change_page(crowded, "Doors", lambda rows: rows.extend([rows[0]] * (257 - len(rows))))
        self.assertIn("Row count violation", " ".join(issues(crowded)))
