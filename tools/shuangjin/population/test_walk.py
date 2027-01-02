"""Walking distances against the survey. `python -B -m unittest tools.shuangjin.population.test_walk`"""
import json
import math
import random
import unittest
from collections import Counter

import numpy as np
from scipy.sparse.csgraph import connected_components

from tools.shuangjin.common.frame import ROOT, load_city, plan
from tools.shuangjin.population.walk import CLIMB, Walk, beds
from tools.shuangjin.survey import geom

ISLAND = {"D1", "D2"}


class WalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.walk, cls.city = Walk(), load_city()
        cls.streets = {s["id"]: s["points"] for s in cls.city["streets"]}

    def between(self, a, b):
        return self.walk.metres(self.walk.node_point(*a), self.walk.node_point(*b))

    def assertStreet(self, name, slack=.09):
        """The model may cut a corner inside the street, and its eight directions add up to 8 %."""
        points = self.streets[name]
        drawn = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        walked = self.between(points[0], points[-1])
        self.assertGreater(walked, drawn * .96, name)
        self.assertLess(walked, drawn * (1 + slack) + 1, name)

    def test_beds(self):
        self.assertEqual(Counter(b["type"] for b in beds().values()), {"Plank": 200, "Made": 77, "Canopy": 80, "Pallet": 16})
        lots = {lot["id"]: lot["district"] for lot in self.city["lots"]}
        for name, bed in beds().items():
            self.assertTrue(name.startswith(bed["room"] + "_B") and bed["room"].startswith(bed["lot"] + "_"), name)
            self.assertTrue(lots[bed["lot"]].startswith(bed["district"]), name)
            self.assertLess(math.dist(plan(*bed["atCm"]), self.walk.node_bed(bed_id=name).at), .1, name)

    def test_everything_is_connected(self):
        far = self.walk.from_node(self.walk.node_lot("D2-01"))
        ends = {name: self.walk.node_bed(name) for name in beds()}
        ends |= {name: self.walk.node_lot(name) for name in self.walk.houses}
        ends |= {room: self.walk.node_room(room) for house in self.walk.houses.values() for room in house.centres}
        self.assertEqual([name for name, node in ends.items() if not math.isfinite(far(node))], [])

    def test_never_shorter_than_the_straight_line_and_the_same_both_ways(self):
        pick = random.Random(7)
        nodes = [self.walk.node_bed(b) for b in pick.sample(sorted(beds()), 30)]
        nodes += [self.walk.node_room(r) for r in ("D1-01_Den", "D3-02_Council", "D4-01_Inn4", "D6-02_Fire")]
        nodes += [self.walk.node_point(78, 227, 2), self.walk.node_point(156, 254, 4)]
        far = [[self.walk.from_node(a)(b) for b in nodes] for a in nodes]
        straight = [[math.dist(a.at, b.at) for b in nodes] for a in nodes]
        self.assertTrue((np.array(far) >= np.array(straight) - .001).all())
        self.assertLess(abs(np.array(far) - np.transpose(far)).max(), .01)

    def test_streets_measure_what_the_survey_draws(self):
        for name in ("ST-00c", "ST-04b", "ST-27b", "ST-39", "ST-47", "ST-58a"):
            self.assertStreet(name)

    def test_only_the_two_bridges_reach_the_island(self):
        ground = self.walk.ground
        e, s, _ = ground.points.T
        dry = np.ones(len(e), bool)
        for crossing in self.city["crossings"]:
            middle = crossing["centre"]
            dry &= np.hypot(e - middle[0], s - middle[1]) > 5
        graph = self.walk.graph[:len(e), :len(e)][dry][:, dry]
        part = np.full(len(e), -1)
        part[dry] = connected_components(graph, directed=False)[1]
        sides = {}
        for lot in self.city["lots"]:
            cell, _ = ground.nearest(*lot["approach"]["to"])
            sides.setdefault(lot["district"][:2] in ISLAND, set()).add(part[cell])
        self.assertEqual([len(sides[True]), len(sides[False])], [1, 1])
        self.assertFalse(sides[True] & sides[False])

    def test_no_step_is_too_high(self):
        i, j, _ = self.walk.ground.legs
        high = self.walk.ground.points[:, 2]
        self.assertLessEqual(abs(high[i] - high[j]).max(), CLIMB)

    def test_the_court_wall_has_to_be_walked_round(self):
        north, south = (285, 245, 10), (285, 249, 10)  # both sides of the wall along S 247
        self.assertGreater(self.between(north, south), 10)

    def test_fronts(self):
        """The door is the recorded public one, and the way from it to the street crosses no other house."""
        public = {}
        for path in (ROOT / "Content/Data/Crossings").glob("SJ_Doors_D*.json"):
            for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
                if "Public" in (row["from"], row["to"]):
                    public.setdefault(row["buildingId"], []).append(plan(*row["locationCm"]))
        for lot in self.city["lots"]:
            door, end = self.walk.node_lot(lot["id"]).at, lot["approach"]["to"]
            if lot["family"] != "shed":  # landmarks have a porch in front of the leaves, up to 3.9 m deep
                slack = 4 if lot["family"] == "landmark" else .2
                self.assertLess(min(math.dist(door, p) for p in public[lot["id"]]), slack, lot["id"])
            line = np.linspace(door[:2], end[:2], 60).T
            hit = [o["id"] for o in self.city["lots"] if o["id"] != lot["id"] and geom.inside(geom.lot_rect(o), *line).any()]
            self.assertEqual(hit, [], lot["id"])

    def test_upstairs_costs_the_stair(self):
        """D2-02: from the bedroom to the front door there is a flight of 5.72 m that climbs 4 m."""
        far = self.walk.metres(self.walk.node_room("D2-02_R5"), self.walk.node_lot("D2-02"))
        self.assertGreater(far, math.hypot(5.72, 4) + 5)
        self.assertLess(far, 30)

    def test_spots_that_nobody_can_reach_are_refused(self):
        lot = self.city["lots"][0]
        with self.assertRaisesRegex(ValueError, "inside " + lot["id"]):
            self.walk.node_point(lot["e"], lot["s"])
        with self.assertRaisesRegex(ValueError, "no walkable ground"):
            self.walk.node_point(155, 158, 7.9)  # open water 12 m beside the bridge
        with self.assertRaisesRegex(ValueError, "no walkable ground"):
            self.walk.node_point(140.4, 158.8, 0)  # the water under it
        with self.assertRaisesRegex(ValueError, "nothing under it"):
            self.walk.node_point(140.4 + 5, 158.8, 7.9)  # in the air, 2 m from the parapet
        self.assertLess(self.walk.node_point(140.4 + 2, 158.8, 7.9).lead, .5)

    def test_the_way_round_the_den_stair(self):
        """The outside stair of the den is a solid ramp. No cell lies under it, and its foot can still be reached."""
        lot = self.city["lots"][0]
        inside = [geom.lot_local(lot, e, s) for e, s, _ in self.walk.ground.points if abs(e - lot["e"]) < 15 and abs(s - lot["s"]) < 15]
        self.assertFalse([p for p in inside if 4.5 < p[0] < 9.7 and 6.5 < p[1] < 8.05])
        self.assertLess(self.walk.metres(self.walk.node_room("D1-01_Loft"), self.walk.node_room("D1-01_Den")), 65)


if __name__ == "__main__":
    unittest.main()
