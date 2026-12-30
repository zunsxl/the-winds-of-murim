"""The days of the residents keep every rule, and every rule catches a day that breaks it.

  python -B -m unittest tools.shuangjin.population.test_days

The broken days start from three made-up ones, for an innkeeper by day, their night host and a late cook across the lane.
"""
import copy
import unittest

from tools.shuangjin.population import check, days

ROWS, SITES, _, HAUNTS = check.load()
PLACES = {p["id"]: p for p in SITES}
LANDING, PORCH, SHOP = "D4-TeahouseLanding", "D4-06_R1", "D4-07_R1"
MADE = {
    83: (["Home", LANDING], ["Work"], ["Home", LANDING], ["Work", SHOP], ["Home", PORCH], ["Home"], ["Bed"]),
    85: (["Home", LANDING], ["Bed"], ["Bed"], ["Home", SHOP], ["Home", PORCH], ["Work", "Home"], ["Work"]),
    86: (["Bed"], ["Home", SHOP], ["Home", LANDING], ["Work", SHOP], ["Work"], ["Work", "@83"], ["Bed"]),
}
SPOTS = [
    {"id": LANDING, "name": "Teahouse landing", "district": "D4", "lot": "", "atCm": PLACES[LANDING]["atCm"],
     "open": ["dawn", "midday"], "does": "Watches the first boats from the steps"},
    {"id": PORCH, "name": "Dumpling porch", "district": "D4", "lot": "D4-06", "open": ["dusk"],
     "does": "Eats dumplings off the rail"},
    {"id": SHOP, "name": "Shop porch", "district": "D4", "lot": "D4-07", "open": ["morning", "afternoon"],
     "does": "Reads the notices by the door"},
]


class Real(unittest.TestCase):
    def test_every_day_is_valid(self):
        self.assertEqual(days.faults(ROWS, PLACES, HAUNTS), [])


class Made(unittest.TestCase):
    """One change to sound days at a time."""

    def setUp(self):
        self.rows = [{**copy.deepcopy(r), "day": dict(zip(days.PARTS, copy.deepcopy(MADE[r["id"]])))} for r in ROWS if r["id"] in MADE]
        self.haunts = copy.deepcopy(SPOTS)
        self.by = {r["id"]: r for r in self.rows}
        self.spot = {h["id"]: h for h in self.haunts}

    def found(self):
        return days.faults(self.rows, PLACES, self.haunts)

    def assertOnly(self, text):
        """This fault and no other."""
        found = self.found()
        self.assertEqual([text in f for f in found], [True], found)

    def assertFault(self, text):
        self.assertIn(text, " | ".join(self.found()))


class Lists(Made):
    def test_the_made_up_days_are_sound(self):
        self.assertEqual(self.found(), [])

    def test_no_day(self):
        del self.by[85]["day"]
        self.assertOnly("1 residents have no day: 85")

    def test_a_day_has_its_seven_parts_in_order(self):
        night = self.by[85]["day"].pop("night")
        self.assertOnly("resident 85: the day is not the parts")
        self.by[85]["day"] = {"night": night, **self.by[85]["day"]}
        self.assertOnly("resident 85: the day is not the parts")

    def test_a_part_is_a_list_of_one_to_four(self):
        for wrong in ([], "Home", [1], ["Home", LANDING, "@83", "@86", "Work"]):
            with self.subTest(wrong):
                self.by[85]["day"]["dawn"] = wrong
                self.assertOnly("resident 85: the day is not the parts")

    def test_unknown_places(self):
        for wrong in ("D4-Moon", "@999", "@086", "home", "Beds", ""):
            with self.subTest(wrong):
                self.by[83]["day"]["dusk"][1] = wrong
                self.assertFault(f"resident 83: dusk {wrong}: there is no such place")

    def test_the_same_entry_twice(self):
        self.by[83]["day"]["dusk"].append(PORCH)
        self.assertOnly(f"resident 83: dusk: {PORCH} is there twice")

    def test_two_entries_for_one_place(self):
        self.by[86]["room"] = SHOP
        self.assertOnly(f"resident 86: afternoon: {SHOP} is there twice")

    def test_three_alternatives_are_too_few(self):
        self.by[83]["day"]["afternoon"].pop()
        self.assertOnly("resident 83: 3 parts have an alternative")


class Shifts(Made):
    def test_the_habit_each_shift_starts_with(self):
        for who, part, first in ((83, "dawn", "Home"), (83, "morning", "Work"), (83, "afternoon", "Work"), (86, "morning", "Home"),
                                 (86, "afternoon", "Work"), (86, "dusk", "Work"), (86, "evening", "Work"),
                                 (85, "afternoon", "Home")):
            with self.subTest(f"{who} {part}"):
                self.setUp()
                self.by[who]["day"][part] = ["Home" if first == "Work" else "Work", first]
                self.assertFault(f"resident {who}: {part} {self.by[who]['day'][part][0]}: on the")
                self.assertFault(f"shift it starts with {first}")

    def test_parts_without_a_choice(self):
        for who, part in ((83, "night"), (86, "dawn"), (86, "night"), (85, "morning"), (85, "midday"), (85, "night")):
            with self.subTest(f"{who} {part}"):
                self.setUp()
                self.by[who]["day"][part].append("Home")
                self.assertOnly(f"resident {who}: {part} Home: on the")

    def test_the_post_is_not_deserted(self):
        self.by[83]["day"]["morning"].append("Home")
        self.assertOnly("resident 83: of morning, afternoon at most 1 may have an alternative")
        self.setUp()
        self.by[86]["day"]["dusk"].append("Home")
        self.assertFault("resident 86: of afternoon, dusk, evening at most 2 may have an alternative")

    def test_day_workers_usually_come_home(self):
        self.by[83]["day"].update(dusk=[PORCH, "Home"])
        self.assertEqual(self.found(), [])
        self.by[86]["day"]["evening"][1] = "Home"
        self.by[83]["day"]["evening"] = ["Work", "Home"]
        self.assertOnly("resident 83: is usually out at dusk and in the evening")

    def test_nobody_sleeps_at_another_time(self):
        for who, part in ((83, "evening"), (86, "morning"), (85, "dawn")):
            with self.subTest(f"{who} {part}"):
                self.setUp()
                self.by[who]["day"][part].append("Bed")
                self.assertFault(f"resident {who}: {part} Bed: nobody on the")


class Spots(Made):
    def test_a_haunt_that_is_shut(self):
        self.spot[SHOP]["open"] = ["afternoon"]
        self.assertOnly(f"resident 86: morning {SHOP}: is open only at afternoon")

    def test_an_empty_shop(self):
        self.spot[PORCH]["open"].insert(0, "midday")
        self.assertOnly(f"haunt {PORCH}: nobody who works in D4-06 is sure to be there at midday")

    def test_a_worker_who_is_there_only_now_and_then(self):
        self.by[86]["day"].update(afternoon=["Work"], dusk=["Work", "Home"])
        self.assertOnly(f"haunt {PORCH}: nobody who works in D4-06 is sure to be there at dusk")

    def test_a_stall_without_a_seller(self):
        """Whoever only sits, washes or plays outdoors needs nobody. Whoever buys needs somebody at the post there."""
        self.spot[LANDING]["does"] = "Buys fried fish on the steps"
        self.assertEqual(self.found(), [f"haunt {LANDING}: nobody who works in {LANDING} is sure to be there at {p}" for p in ("dawn", "midday")])
        self.by[85]["workplace"], self.by[85]["room"] = LANDING, ""
        self.by[85]["day"].update(dawn=["Work"], midday=["Work"])
        self.assertNotIn("is sure to be there", " | ".join(self.found()))

    def test_a_haunt_nobody_visits(self):
        self.haunts.append({**self.spot[SHOP], "id": "D4-07_R2"})
        self.assertOnly("haunt D4-07_R2: nobody goes there")

    def test_fields_of_a_haunt(self):
        for change, text in (({"open": []}, "open is not a list of parts"), ({"open": ["afternoon", "morning"]}, "open is not a list"),
                             ({"open": ["noon"]}, "open is not a list"), ({"open": "morning"}, "neither a room"),
                             ({"does": "Eats. Then leaves"}, "one short phrase"), ({"name": " "}, "has no name"),
                             ({"district": "D5"}, "does not lie in D5"), ({"lot": "D4-06"}, "is no room of D4-06"),
                             ({"lot": "D9-99"}, "is no room of D9-99"), ({"lot": ""}, "neither a room"),
                             ({"atCm": [0, 0, 0]}, "neither a room"), ({"extra": 1}, "neither a room")):
            with self.subTest(change):
                self.setUp()
                self.spot[SHOP].update(change)
                self.assertOnly(f"haunt {SHOP}: ")
                self.assertOnly(text)

    def test_outdoor_spots(self):
        for change, text in (({"atCm": [0, 0, 0]}, "stands elsewhere"),
                             ({"id": "D4-Well", "atCm": [-7960, -11620, 790]}, "nothing under it"),
                             ({"id": "D4-" + "W" * 62}, "does not lie in"),
                             ({"id": "D4-Well", "atCm": [0, 0]}, "haunt D4-Well"), ({"id": "D4-07"}, "has the id of a building")):
            with self.subTest(change):
                self.setUp()
                self.spot[LANDING].update(change)
                self.assertFault(text)

    def test_a_haunt_listed_twice(self):
        self.haunts.append(dict(self.spot[SHOP]))
        self.assertOnly(f"haunt {SHOP} is listed 2 times")

    def test_no_haunts(self):
        self.haunts.clear()
        self.assertFault("Haunts.json is missing or empty")

    def test_two_names_for_one_spot(self):
        self.haunts.append({**self.spot[LANDING], "id": "D4-Steps"})
        self.assertFault("2 haunts stand at")


class Visits(Made):
    def test_only_friends(self):
        next(t for t in self.by[86]["ties"] if t["to"] == 83)["type"] = "Quarrel"
        self.assertOnly("resident 86: evening @83: is no friend")

    def test_a_friend_who_may_be_out(self):
        self.by[83]["day"]["evening"].append(LANDING)
        self.spot[LANDING]["open"].append("evening")
        self.assertOnly(f"resident 86: evening @83: may be out, their evening is Home, {LANDING}")

    def test_a_friend_at_work(self):
        self.by[83]["day"]["dusk"].append("@86")
        self.assertOnly("resident 83: dusk @86: may be out")


class Walks(Made):
    def test_the_limits(self):
        """180, 360 and 450 s, less a minute, at 1.4 m/s."""
        self.assertEqual([round(days.limit(p)) for p in days.PARTS], [168, 420, 168, 546, 168, 420, 546])

    def far(self, name):
        """The shop porch moves to another house."""
        self.haunts[2].update(id=name, lot=name.split("_")[0], district=name[:2])
        for row in self.rows:
            row["day"] = {p: [name if e == SHOP else e for e in v] for p, v in row["day"].items()}

    def test_too_far_to_come_back_from(self):
        """184 m is short enough for a morning or an afternoon, and too long for the midday and the dusk that follow."""
        self.far("D3-27_R1")
        found = self.found()
        self.assertEqual(sum("afternoon D3-27_R1 to dusk" in f and "the limit is 168 m" in f for f in found), 5, found)
        self.assertEqual(sum("morning D3-27_R1 to midday" in f for f in found), 2, found)
        self.assertEqual(len(found), 7, found)

    def test_an_evening_out_ends_near_the_bed(self):
        """184 m again. Work may lie further away than an evening out."""
        self.assertEqual([round(days.limit("night", away)) for away in (False, True)], [546, 168])
        self.haunts.append({**self.spot[SHOP], "id": "D3-27_R1", "lot": "D3-27", "district": "D3", "open": ["evening"]})
        self.by[83]["day"]["evening"].append("D3-27_R1")
        self.by[86]["day"]["evening"][1] = "Home"
        self.assertOnly("resident 83: evening D3-27_R1 to night Bed is 184 m, the limit is 168 m")

    def test_the_night_leads_into_the_next_dawn(self):
        self.haunts.append({**self.spot[LANDING], "id": "D4-14_R1", "lot": "D4-14", "open": ["dawn"]})
        del self.haunts[-1]["atCm"]
        self.by[85]["day"]["dawn"][1] = "D4-14_R1"
        self.assertOnly("resident 85: night Work to dawn D4-14_R1 is ")

    def test_long_habits(self):
        """Every habit here is short. A house 184 m off as the habit of two evenings makes 4 of 21 walks long."""
        self.assertEqual([far for _, far in days.habitual(self.rows, days.ready(self.rows, PLACES, self.haunts)[0]) if far > 100], [])
        self.haunts.append({**self.spot[SHOP], "id": "D3-27_R1", "lot": "D3-27", "district": "D3", "open": ["afternoon", "evening"]})
        self.by[83]["day"]["evening"] = ["D3-27_R1"]
        self.by[86]["day"]["evening"] = ["D3-27_R1"]
        self.assertFault("only 17 of 21 habitual walks are at most 100 m. Most of the long ones: resident 83 (2), resident 86 (2)")


class Copies(Made):
    def test_a_visit_to_a_copy(self):
        self.by[83]["model"] = self.by[86]["model"]
        self.assertFault("residents 83 and 86 share model 8 and can meet: evening Home and evening @83")

    def test_a_copy_at_work_beside_the_haunt(self):
        self.by[83]["model"] = self.by[86]["model"]
        self.assertFault(f"can meet: dusk {PORCH} and dusk Work")

    def test_the_same_and_the_adjoining_part(self):
        """83 is on the landing at dawn. The night before and the morning after are too close, the rest is not."""
        self.by[83]["model"] = self.by[85]["model"]
        for part in days.PARTS:
            with self.subTest(part):
                for who, when in ((83, "dawn"), (85, part)):
                    self.by[who]["day"] = {p: [LANDING if p == when else "Work"] for p in days.PARTS}
                meet = [f for f in self.found() if "can meet" in f and LANDING in f]
                text = f"residents 83 and 85 share model 14 and can meet: dawn {LANDING} and {part} {LANDING}, 0 m apart"
                self.assertEqual(meet, [text] if part in ("night", "dawn", "morning") else [])

    def test_two_spots_in_sight_of_each_other(self):
        """Another spot counts as the same place up to 20 m away. A house nearby has walls."""
        here = days.stop(self.by[83], LANDING, self.by, PLACES, self.spot)
        for east, private, close in ((19.9, "", True), (20.1, "", False), (5., "Home", False)):
            with self.subTest(east, private=private):
                x, *rest = here.node.at
                there = here._replace(entry=private or "D4-Elsewhere", house="D4-Elsewhere", node=here.node._replace(at=(x + east, *rest)))
                self.assertEqual(days.close(here, there), close)

    def test_two_shifts_at_one_post(self):
        """Late and Night can share an evening. Relieving each other at the end of a part is fine."""
        self.by[86].update(model=self.by[85]["model"], workplace="D4-05", room=self.by[85]["room"])
        meet = "residents 85 and 86 share model 14 and can meet: evening Work and evening Work, 0 m apart"
        self.assertFault(meet)
        self.by[85]["day"]["evening"] = [SHOP]
        text = " | ".join(self.found())
        self.assertNotIn("evening Work and evening Work", text)
        self.assertNotIn("night Work and evening Work", text)

    def test_a_copy_at_work_in_the_house_of_the_other(self):
        self.by[83]["model"] = self.by[85]["model"]
        self.assertFault("residents 83 and 85 share model 14 and can meet: afternoon Work and afternoon Home")
        self.by[85]["day"].update(morning=[SHOP], midday=["Home"], afternoon=[SHOP])
        self.assertFault("residents 83 and 85 share model 14 and can meet: morning Work and midday Home")


class Near(Made):
    def table(self, who):
        return days.near(self.by[who], {r["id"]: r for r in ROWS} | self.by, PLACES, self.spot)

    def test_a_day_as_written(self):
        text = self.table(83)
        self.assertIn("83 Luo Suwen, innkeeper, Day shift, model 5", text[0])
        self.assertIn("Friend @86", text[2])
        self.assertIn("sure to be at home: never", text[2])
        self.assertTrue(any("@83" in line and line.endswith("sure to be at home: evening") for line in self.table(86)))
        self.assertEqual([line.split()[9] for line in text[-3:]], [PORCH, SHOP, LANDING])
        self.assertEqual(text[-3].split()[2:9], ["(ok)", "(ok)", "(ok)", "(ok)", "ok", "(ok)", "."])

    def test_without_a_day(self):
        del self.by[85]["day"]
        self.assertIn("there is no day yet", " ".join(self.table(85)))
        self.assertEqual(self.table(85)[-1].split()[2:9], ["ok", ".", ".", "(ok)", "(ok)", "(ok)", "."])


if __name__ == "__main__":
    unittest.main()
