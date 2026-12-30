"""The residents keep every rule, and every rule catches a record that breaks it.

  python -B -m unittest tools.shuangjin.population.test_check
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.shuangjin.population import check

ROWS, PLACES, BEDS = check.load()


class Data(unittest.TestCase):
    def test_every_record_is_valid(self):
        self.assertEqual(check.pages() + check.faults(ROWS, PLACES, BEDS), [])

    def test_nine_in_ten_live_near_work(self):
        far = check.walks(ROWS, {p["id"]: p for p in PLACES}).values()
        self.assertGreaterEqual(sum(m <= 100 for m in far), 225)

    def test_the_bed_table_adds_up(self):
        table = check.supply(ROWS, {p["id"]: p for p in PLACES}, BEDS)
        self.assertEqual(sum(q["live"] for q in table), 250)
        self.assertEqual(sum(q["work"] for q in table), 250)
        self.assertEqual(sum(q["visitors"] for q in table), 60)
        for q in table:
            self.assertEqual(q["private"] + q["lodging"], q["live"] + q["visitors"] + q["spare"], q["district"])


class Broken(unittest.TestCase):
    """One change to sound data at a time. The verdict has to name it."""

    def setUp(self):
        self.rows, self.places, self.beds = (copy.deepcopy(t) for t in (ROWS, PLACES, BEDS))
        self.by = {r["id"]: r for r in self.rows}

    def assertFault(self, text):
        self.assertIn(text, " | ".join(check.faults(self.rows, self.places, self.beds)))

    def swap(self, one, two, *keys):
        for key in keys:
            one[key], two[key] = two[key], one[key]

    def two(self, rule):
        """The first two residents that fit the rule."""
        return next((a, b) for a in self.rows for b in self.rows if a["id"] < b["id"] and a["id"] > 24 and rule(a, b))

    def test_fields(self):
        self.rows[0]["frail"] = 1
        self.assertFault("fields or types differ")

    def test_missing_field(self):
        del self.rows[3]["habit"]
        self.assertFault("fields or types differ")

    def test_names_and_habits(self):
        self.rows[1]["name"] = self.rows[0]["name"]
        self.rows[1]["habit"] = self.rows[0]["habit"]
        self.assertFault("name '")
        self.assertFault("habit '")

    def test_one_missing(self):
        self.rows.pop()
        self.assertFault("the ids are not 1 to 250")

    def test_kind_and_costume(self):
        self.by[11]["kind"] = "Labourer"
        self.assertFault("model 11 is no Labourer")

    def test_the_first_24_keep_their_model(self):
        self.swap(self.by[13], self.by[5], "model")
        self.assertFault("the first 24 keep their own model")

    def test_no_bed(self):
        self.rows[0]["bed"] = "D9-01_R1_B1"
        self.assertFault("there is no bed")

    def test_two_in_a_bed(self):
        one, two = self.two(lambda a, b: a["household"] == b["household"])
        two["bed"] = one["bed"]
        self.assertFault("is used 2 times")

    def test_somebody_elses_house(self):
        self.rows[0]["household"] = "D4-01"
        self.assertFault("the bed stands in")

    def test_visitors_keep_their_beds(self):
        next(b for b in self.beds if b["use"] == "Visitor")["use"] = "Spare"
        self.assertFault("59 beds are kept for 60 visitors")

    def test_visitors_sleep_in_lodgings(self):
        guest = next(b for b in self.beds if b["use"] == "Visitor")
        home = next(b for b in self.beds if b["use"] == "Spare" and check.uses()[b["lot"]] not in check.LODGINGS)
        self.swap(guest, home, "use")
        self.assertFault("for a visitor is no lodging")

    def test_invented_bed(self):
        self.beds.append({**self.beds[0], "id": "D1-01_Loft_B9", "use": "Spare"})
        self.assertFault("Beds.json is not the furnished city")

    def test_workplace_and_room(self):
        self.rows[0]["workplace"] = "D7-Moon"
        self.assertFault("there is no workplace")

    def test_room_of_another_house(self):
        one, two = self.two(lambda a, b: a["room"] and b["room"] and a["workplace"] != b["workplace"])
        one["room"] = two["room"]
        self.assertFault("does not belong to")

    def test_shops_shut_at_night(self):
        next(r for r in self.rows if r["kind"] == "Householder")["shift"] = "Night"
        self.assertFault("sleeps at night")

    def test_ties_go_both_ways(self):
        self.rows[0]["ties"][0]["type"] = "Lover"
        self.assertFault("is not returned")

    def test_nobody_without_ties(self):
        self.rows[0]["ties"] = []
        self.assertFault("0 ties")

    def test_household_of_copies(self):
        one, two = self.two(lambda a, b: a["household"] == b["household"] and a["workplace"] != b["workplace"]
                            and a["kind"] == b["kind"] and a["model"] != b["model"])
        two["model"] = one["model"]
        self.assertFault("and a household")

    def test_shift_of_copies(self):
        one, two = self.two(lambda a, b: a["workplace"] == b["workplace"] and a["household"] != b["household"]
                            and a["kind"] == b["kind"] and check.together(a["shift"], b["shift"]))
        two["model"] = one["model"]
        self.assertFault("and a work shift")

    def test_long_ways_to_work(self):
        # Everyone moves into the bed of the person half the city away. Ties and copies keep their own rules.
        beds = [(r["bed"], r["household"]) for r in self.rows]
        for row, (bed, house) in zip(self.rows, beds[125:] + beds[:125]):
            row["bed"], row["household"] = bed, house
        self.assertIn("live within 100 m of their work", " | ".join(check.near(self.rows, {p["id"]: p for p in self.places})))

    def test_first_24_work_where_they_stand(self):
        self.swap(self.by[17], self.by[1], "workplace", "room")
        self.assertIn("from where Orchard stands", " | ".join(check.first(self.rows, {p["id"]: p for p in self.places})))


class Files(unittest.TestCase):
    def test_page_of_another_district(self):
        with tempfile.TemporaryDirectory() as folder:
            check.write(Path(folder) / "Residents_D1.json", ROWS[-1:])
            self.assertEqual(len(check.pages(folder)), 1)

    def test_a_written_page_reads_back(self):
        with tempfile.TemporaryDirectory() as folder:
            check.write(Path(folder) / "Beds.json", BEDS)
            self.assertEqual(json.loads((Path(folder) / "Beds.json").read_text(encoding="utf-8"))["rows"], BEDS)


if __name__ == "__main__":
    unittest.main()
