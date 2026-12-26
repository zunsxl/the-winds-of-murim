"""Regression checks on the Crossings survey, runtime pages and authored room tables."""
from collections import Counter
from copy import deepcopy
import unittest

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey import district_coverage as dc


class DistrictCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = load_city()
        cls.pages = dc._pages()
        data = dc.coverage(cls.city, cls.pages)
        cls.routes, cls.lots = data["routes"], data["lots"]

    def test_complete_ground_inventory_and_room_ownership(self):
        self.assertEqual(Counter(r["district"] for r in self.routes.values()),
                         {"D1": 6, "D2": 12, "D3": 16, "D4": 27, "D5": 22, "D6": 15})
        self.assertEqual(len(self.lots), 213)
        self.assertEqual(sum(len(r["doors"]) for r in self.lots.values()), 302)
        levels = [rooms for lot in self.lots.values() for rooms in lot["storeys"].values()]
        self.assertEqual(len(levels), 343)
        self.assertEqual(len({room for rooms in levels for room in rooms}), 1066)
        self.assertNotIn("LNK_Skiff", self.routes)
        self.assertNotIn("HUB_Freight", self.routes)

    def test_dossier_entrances_on_each_district_route(self):
        for district, (street, width, lot, room) in enumerate((
                ("00a", 600, "D1-02", "R1"), ("02", 400, "D2-12", "R2"), ("13", 300, "D3-21", "R2"),
                ("04d", 300, "D4-24", "R2"), ("03a", 400, "D5-05", "R2"), ("05a", 400, "D6-08", "R2")), 1):
            with self.subTest(lot=lot):
                key = f"LNK_ST-{street}"
                route, record = self.routes[key], self.lots[lot]
                self.assertEqual((route["district"], route["widthCm"]), (f"D{district}", width))
                self.assertIn(lot, route["approachLots"])
                self.assertEqual(record["approachLinks"], [key])
                self.assertIn(f"{lot}_{room}", record["storeys"][f"{lot}_Sp_01"])
                if district == 1:
                    self.assertEqual(record["doors"], [])
                else:
                    self.assertIn(f"{lot}_Door_01", record["doors"])

    def test_packing_lane_neighbours_are_not_inferred_entrances(self):
        lane = self.routes["LNK_ST-02"]
        self.assertEqual(len(lane["samplesCm"]), 39)
        self.assertEqual(lane["nearbyLots"]["D1"], ["D1-01", "D1-02", "D1-05", "D1-08", "D1-09"])
        self.assertEqual(len(lane["nearbyLots"]["D2"]), 14)
        self.assertEqual(lane["approachLots"], [f"D2-{i:02d}" for i in range(3, 14)])
        self.assertIn("D5-27", self.routes["LNK_ST-04d"]["approachLots"])
        self.assertEqual(self.lots["D5-27"]["district"], "D5")

    def test_reciprocal_junctions_and_shared_approaches(self):
        self.assertIn("LNK_ST-00b", self.routes["LNK_ST-00c"]["crossDistrictJunctions"])
        self.assertIn("LNK_ST-05a", self.routes["LNK_ST-58a"]["crossDistrictJunctions"])
        for key, route in self.routes.items():
            for other in route["crossDistrictJunctions"]:
                self.assertIn(key, self.routes[other]["crossDistrictJunctions"])
        self.assertEqual(self.lots["D4-02"]["approachLinks"], ["LNK_ST-26", "LNK_ST-44"])

    def test_wrong_level_is_not_a_connection(self):
        city = deepcopy(self.city)
        lot = next(lot for lot in city["lots"] if lot["id"] == "D2-12")
        lot["approach"]["to"][2] += 1
        with self.assertRaisesRegex(ValueError, "D2-12: no surveyed street"):
            dc.coverage(city, self.pages)

    def test_stale_link_or_missing_storey_fails(self):
        pages = deepcopy(self.pages)
        key = "LNK_ST-02"
        district, link = pages["Links"].pop(key)
        with self.assertRaisesRegex(ValueError, "Ground links"):
            dc.coverage(self.city, pages)
        for replacement in ((1, link), (district, dict(link, widthCm=300))):
            pages["Links"][key] = replacement
            with self.assertRaisesRegex(ValueError, key):
                dc.coverage(self.city, pages)
        pages["Links"][key] = (district, link)
        del pages["Spaces"]["D2-12_Sp_02"]
        with self.assertRaisesRegex(ValueError, "Spaces"):
            dc.coverage(self.city, pages)


if __name__ == "__main__":
    unittest.main()
