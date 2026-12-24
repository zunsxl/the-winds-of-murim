"""Release the lantern court only with its rooms, doors and street connections."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/city"))

import build_layout
from shuangjin_lantern_court import COURT_IDS
from shuangjin_v3_validate import _validate_root_and_pages


def district(files, kind):
    return [
        row
        for name, data in files.items() if name.startswith(f"SJ_{kind}_D4_")
        for row in json.loads(data)["rows"]
    ]


class LanternCourt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build_layout.generate_layout_files(ROOT)
        cls.lots = {b["id"]: b for b in district(cls.files, "Lots") if b["id"] in COURT_IDS}
        cls.rooms = [s for s in district(cls.files, "Spaces") if s["buildingId"] in COURT_IDS]

    def test_trade_floors_and_upper_rooms(self):
        expected = {
            65: ("LanternCraft", ["Workshop", "FamilyLiving"]),
            66: ("CalligraphyShop", ["MerchantShop", "PrivateStudy", "Bedroom"]),
            67: ("LanternCraft", ["Workshop"]),
            68: ("SweetShop", ["Kitchen"]),
            69: ("TeaParlor", ["TeaParlor", "Bedroom"]),
            70: ("CalligraphyShop", ["Workshop", "Bedroom"]),
        }
        self.assertEqual(len(self.lots), 6)
        self.assertEqual(len(self.rooms), 11)
        for number, (trade, purposes) in expected.items():
            key = f"BLD_D4_{number:03d}"
            lot = self.lots[key]
            self.assertEqual(lot["design"], f"SM_Kit_D4_{number - 54}")
            self.assertEqual(lot["streetLinkId"], "LNK_D4_NorthLanternCross")
            self.assertEqual(lot["use"], trade)
            rooms = [s for s in self.rooms if s["buildingId"] == key]
            self.assertEqual([s["purpose"] for s in rooms], purposes)
            for i, room in enumerate(rooms):
                self.assertEqual(room["floor"], i)
                self.assertEqual(room["anchorCm"], [0, 0, 360 * i])
                self.assertEqual(room["stairLinkId"] != "None", len(rooms) > 1)
            air = [l for l in district(self.files, "Links") if l["ownerId"] == key and l["kind"] == "air"]
            self.assertEqual([(l["from"], l["to"]) for l in air], [(rooms[-1]["id"], "AIR_D4_Overhead")])
            cover = [c for c in district(self.files, "Cover") if c["ownerId"] == key]
            self.assertEqual(len(cover), 1)
            box = cover[0]["boxCm"]
            self.assertEqual(box[2], lot["centerCm"][2])
            self.assertGreaterEqual(box[5] - box[2], rooms[-1]["clearBoxCm"][5])

    def test_open_fronts_and_working_entries_are_distinct(self):
        openings = {"BLD_D4_065", "BLD_D4_067", "BLD_D4_069"}
        self.assertEqual({k for k, b in self.lots.items() if b["apertureKind"] == "OpenStorefront"}, openings)
        self.assertEqual({k for k, b in self.lots.items() if b["storefrontFrame"]}, openings)
        self.assertEqual({s["id"] for s in self.rooms if s["hasOpenFrontCounter"]},
                         {key + "_Sp_01" for key in openings})
        doors = [d for d in district(self.files, "Doors") if d["buildingId"] in COURT_IDS]
        self.assertEqual(len(doors), 5)
        ground = {d["buildingId"]: d["variant"] for d in doors if d["from"].startswith("PUB_")}
        self.assertEqual(ground, {
            "BLD_D4_066": "SlidingLattice",
            "BLD_D4_068": "CourtyardGate",
            "BLD_D4_070": "DoubleHinged",
        })
        upper = {d["buildingId"]: d["variant"] for d in doors if d["to"].endswith("_Sp_02")}
        self.assertEqual(upper, {"BLD_D4_065": "SlidingLattice", "BLD_D4_069": "SlidingLattice"})

    def test_removing_one_shop_does_not_reassign_others(self):
        # Remove a three-storey shop from the middle of the row. The census
        # must reject the loss even though D4 is still over its minimum.
        target = "BLD_D4_066"
        kept = tuple(b for b in build_layout.COURT_BUILDINGS if b["id"] != target)
        with patch.object(build_layout, "COURT_BUILDINGS", kept):
            fewer = build_layout.generate_layout_files(ROOT)
        errors = []
        _validate_root_and_pages(fewer, errors)
        self.assertIn("D4 Standing: expected 72, got 71", errors)
        self.assertIn("D4 Spaces: expected 143, got 140", errors)
        for kind in ("Lots", "Spaces", "Doors", "Cover", "Links", "Connectives", "Stalls", "Scenes"):
            before = district(self.files, kind)
            expected = [row for row in before if row.get("buildingId", row.get("ownerId", row.get("id"))) != target]
            self.assertEqual(district(fewer, kind), expected, kind)
        for name, data in self.files.items():
            if name.startswith("SJ_") and "_D4_" not in name:
                self.assertEqual(fewer[name], data, name)


if __name__ == "__main__":
    unittest.main()
