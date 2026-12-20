"""T-TOOL-30. Reload the D5 court, orchard and crest against the published layout."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / path) for path in ("dcc", "ue_import", "art")]

import assemble_shuangjin as assembly
import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as placement
import shuangjin_common as sj
import test_shuangjin_sites as sites
from regions.shuangjin import d5
from regions.shuangjin.d5 import subzone_c, subzone_d


def world_aabb(item):
    verts = sites.world(np.asarray(sites.mesh(item["variant"]).render_verts_m) * 100.0, item)
    return verts.min(axis=0), verts.max(axis=0)


def boxes_overlap(box_a, box_b, tol=0.2):
    ov = np.minimum(box_a[1], box_b[1]) - np.maximum(box_a[0], box_b[0])
    return bool((ov > tol).all())


def world_item(row, item):
    if "locationCm" in item:
        return dict(item, yawDeg=row["workYawDeg"] + item["yawDeg"])
    return dict(item, yawDeg=row["yawDeg"] + item["yawDeg"],
                locationCm=sj.transform_cm(item["offsetCm"], row["centerCm"], row["yawDeg"]))


class ScholarCourtAndCrest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.links = {r["id"]: r for r in cls.layout["Links"]}
        # Use the integrated compiler's published, quantized pitch and support graph.
        assembly.check_outdoor(cls.layout, {k: v for d in range(1, 7) for k, v in sites.placements(d).items()},
                               cls.catalog)
        cls.outdoor = {r["id"]: r for r in assembly.outdoor_recipes() if r["district"] == 5}
        cls.street = list(sites.triangles(sites.mesh("SM_Street_D5_Connections")))
        cls.plan = placement.Plan(cls.layout, cls.catalog)
        cls.plan.infrastructure()
        cls.plan.buildings(lambda x, y: scenes.grade(cls.heights, x, y))
        subzone_c.build_site_items(cls.plan)
        subzone_d.build_site_items(cls.plan)

    def assert_grounded(self, item):
        feet = sites.feet(item)
        land = sites.landscape(self.heights, feet)
        for kind, faces in self.street:
            z = np.maximum(sites.surface(faces, feet, 250), land)
            self.assertLessEqual(float(abs(feet[:, 2] - z).max()), 1.0, (item["id"], kind))

    def assert_supported(self, item, parent, collision=False):
        feet = sites.feet(item)
        for kind, faces in sites.triangles(sites.mesh(parent["variant"])):
            if kind == "collision" and not collision:
                continue
            z = sites.surface(sites.world(faces, parent), feet, 4)
            self.assertLessEqual(float(abs(feet[:, 2] - z).max()), 1.0, (item["id"], parent["id"], kind))

    def test_well_stair_margin_and_courtyard_bearing(self):
        anchor = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D5_053")
        self.assertEqual(anchor["centerCm"], [18525, 1710, 1948])
        well = self.plan.rows[anchor["id"]]
        self.assertEqual(well["locationCm"][:2], anchor["centerCm"][:2])
        climb = self.links["LNK_D5_ScholarCourtClimb"]
        path = np.asarray(climb["pointsCm"])[:, :2]
        delta = np.diff(path, axis=0)
        to_well = well["locationCm"][:2] - path[:-1]
        t = np.clip((to_well * delta).sum(1) / (delta * delta).sum(1), 0, 1)
        distance = np.linalg.norm(to_well - t[:, None] * delta, axis=1).min()
        radius = max(self.catalog[well["variant"]]["spanCm"][:2]) / 2
        margin = distance - climb["widthCm"] / 2 - radius
        self.assertGreaterEqual(margin, 100)
        self.assertAlmostEqual(margin, 296.0, places=1)
        self.assertEqual(well["supportId"], "Street_D5")
        self.assert_grounded(well)

    def test_scholar_well_props_follow_relocated_frame(self):
        rows = self.plan.rows
        props = {k: v for k, v in rows.items() if k.startswith("ScholarWell_")}
        self.assertEqual(set(props), {"ScholarWell_" + name for name in (
            "WellCup", "WellRope", "Bonsai", "BrushTable", "OpenLeaf", "InkCup", "Brush")})
        for key, row in props.items():
            parent = rows[row["supportId"]]
            self.assert_supported(row, parent)
            frame = rows["CONN_D5_053"] if parent["id"] == "Street_D5" else parent
            self.assertEqual(row["locationCm"], sj.transform_cm(
                row["offsetCm"], frame["locationCm"], frame["yawDeg"]), key)
        # Ensure relocated well & ScholarWell_* clear each other, BLD_D5_055_Sp_01 furniture & lamps.
        well_keys = ["CONN_D5_053", *sorted(props)]
        well_boxes = {k: world_aabb(rows[k]) for k in well_keys}
        for i, k1 in enumerate(well_keys):
            for k2 in well_keys[i + 1:]:
                if rows[k1]["supportId"] == k2 or rows[k2]["supportId"] == k1:
                    continue
                self.assertFalse(boxes_overlap(well_boxes[k1], well_boxes[k2]), (k1, k2))
        for lot in self.layout["Lots"]:
            corners = np.array([sj.transform_cm((u, v, 0), lot["centerCm"], lot["yawDeg"])
                                for u, v in lot["footprintCm"]])
            for key, (lo, hi) in well_boxes.items():
                self.assertTrue(((hi[:2] < corners[:, :2].min(0)) |
                                 (lo[:2] > corners[:, :2].max(0))).any(), (key, lot["id"]))
        for cover in self.layout["Cover"]:
            a, b, _, x, y, _ = cover["boxCm"]
            for key, (lo, hi) in well_boxes.items():
                self.assertTrue(hi[0] < a or lo[0] > x or hi[1] < b or lo[1] > y, (key, cover["id"]))
        lot55 = self.lots["BLD_D5_055"]
        sp55 = next(s for s in self.layout["Spaces"] if s["id"] == "BLD_D5_055_Sp_01")
        door55 = next(d for d in self.layout["Doors"] if d["buildingId"] == "BLD_D5_055")
        items55 = subzone_c.build_room_specs(self.layout)[sp55["id"]](sp55, lot55, self.catalog)
        center55 = sj.transform_cm(sp55["anchorCm"], lot55["centerCm"], lot55["yawDeg"])
        yaw55 = placement.angle(lot55["yawDeg"] + sp55["yawDeg"])
        for it in items55:
            box_it = world_aabb(dict(
                variant=it["variant"],
                locationCm=sj.transform_cm(it["offsetCm"], center55, yaw55),
                yawDeg=placement.angle(yaw55 + it["yawDeg"]),
            ))
            for wk, wbox in well_boxes.items():
                self.assertFalse(boxes_overlap(box_it, wbox), (it["id"], wk))
        # Ensure BLD_D5_055_Door_01 working-door sweep (0..90 deg) clears CONN_D5_053 & ScholarWell_*.
        door_row = rows[door55["doorId"]]
        for sweep in (0, 30, 60, 90):
            door_box = world_aabb(dict(door_row, yawDeg=door_row["yawDeg"] + door_row["hingeSign"] * sweep))
            for wk, wbox in well_boxes.items():
                self.assertFalse(boxes_overlap(door_box, wbox), (door55["doorId"], sweep, wk))
        for i in range(1, 7):
            lamp_var = f"SM_Light_InteriorLamp_{i:02d}"
            off = self.plan.floor_fixture(sp55, lamp_var, door55, items55)
            self.assertIsNotNone(off, lamp_var)
            box_l = world_aabb(dict(
                variant=lamp_var,
                locationCm=sj.transform_cm(off, center55, yaw55),
                yawDeg=yaw55,
            ))
            for wk, wbox in well_boxes.items():
                self.assertFalse(boxes_overlap(box_l, wbox), (lamp_var, wk))

    def test_loaded_counters_and_southern_pitches(self):
        ids = [f"STL_D5_{i:03}" for i in (2, 4, 6, 8, 10, 12, 14, 27, 28)]
        ids.extend(("SCN_D5_43", "SCN_D5_44", "SCN_D5_48", "SCN_D5_49", "SCN_D5_50"))
        for module in (subzone_c, subzone_d):
            self.assertTrue(d5.FROZEN_D5_FBXS.isdisjoint(module.OWNED_CONNECTIVES))
            specs = module.build_stall_and_scene_specs(self.layout, self.heights)
            for bucket in specs.values():
                self.assertTrue(d5.PROTECTED_D5_IDS.isdisjoint(bucket))
        pavilion = self.plan.rows["CONN_D5_079"]
        width, depth, _ = self.catalog[pavilion["variant"]]["spanCm"]
        cloister = scenes.box(pavilion["locationCm"], width, depth, pavilion["yawDeg"])
        for key in ids:
            row = self.outdoor[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            items = {it["id"]: world_item(row, it) for it in row["items"] + row.get("backStock", [])}
            boxes = {ik: world_aabb(iv) for ik, iv in items.items()}
            item_keys = list(items)
            for i, k1 in enumerate(item_keys):
                for k2 in item_keys[i + 1:]:
                    if items[k1]["supportId"] == k2 or items[k2]["supportId"] == k1:
                        continue
                    self.assertFalse(boxes_overlap(boxes[k1], boxes[k2], tol=0.5), (key, k1, k2))
            for item in items.values():
                if item["supportId"] == "Ground":
                    self.assert_grounded(item)
                    w, d, _ = self.catalog[item["variant"]]["spanCm"]
                    footprint = scenes.box(item["locationCm"], w, d, item["yawDeg"])
                    self.assertFalse(scenes.overlaps(cloister, footprint), item["id"])
                else:
                    self.assert_supported(item, items[item["supportId"]])
                if item["variant"].endswith(("Stall_02", "Stall_06", "Stall_10", "Stall_14",
                                             "Stall_34", "Amenity_14")):
                    stock = [it for it in items.values() if it["supportId"] == item["id"]]
                    self.assertGreaterEqual(len(stock), 3, key)
                    self.assertGreaterEqual(len({it["yawDeg"] for it in stock}), 2, key)
        self.assertEqual(self.outdoor["SCN_D5_49"]["lotId"], "CONN_D5_118")
        self.assertEqual(self.outdoor["SCN_D5_50"]["lotId"], "BLD_D5_112")
        self.assertIn("steamSourceCm", self.outdoor["STL_D5_028"])

    def test_shrine_steps_and_incense(self):
        shrine_lo = np.array([-94.0, -94.0, -20.0])
        shrine_hi = np.array([94.0, 94.0, 245.0])
        for key in ("OrchardShrine_Planter", "OrchardShrine_Flask", "CrestShrine_Lamp", "CrestShrine_Incense"):
            obj = self.plan.rows[key]
            owner = "CONN_D5_118" if key.startswith("Orchard") else "CONN_D5_119"
            self.assertEqual(obj["ownerId"], owner)
            self.assert_grounded(obj)
            shrine = self.plan.rows[owner]
            verts = sites.world(np.asarray(sites.mesh(obj["variant"]).render_verts_m) * 100.0, obj)
            local = np.array([sj.local_cm(pt, shrine["locationCm"], shrine["yawDeg"]) for pt in verts])
            self.assertFalse(boxes_overlap((local.min(0), local.max(0)), (shrine_lo, shrine_hi)), (key, owner))
        incense = self.plan.rows["CrestShrine_Incense"]
        self.assertIn("M12", incense["motionIds"])
        self.assertEqual(incense["sourceId"], incense["id"])
        for lamp_key in ("CrestTeaShop_Lamp_L", "CrestTeaShop_Lamp_R"):
            lamp = self.plan.rows[lamp_key]
            self.assertEqual(lamp["ownerId"], "BLD_D5_112")
            self.assertEqual(lamp["supportId"], "BLD_D5_112_Front")
            self.assertTrue(lamp["shelteredInterior"])
            self.assertEqual(lamp["offsetCm"][2], 311.0)

    def test_legacy_rooms_and_crest_shop(self):
        specs = d5.collect_room_specs(self.layout)
        cd_specs = {**subzone_c.build_room_specs(self.layout), **subzone_d.build_room_specs(self.layout)}
        target = {f"BLD_D5_{n:03}" for n in range(53, 93)} | {"BLD_D5_112"}
        covered = set()
        for space in self.layout["Spaces"]:
            bid = space["buildingId"]
            in_cd = space["id"] in cd_specs
            if bid not in target and not in_cd:
                continue
            if bid in target:
                covered.add(bid)
            lot = self.lots[bid]
            recipe = specs[space["id"]]
            items = recipe(space, lot, self.catalog)
            interiors.validate(items, space, self.catalog, lot)
            self.assertEqual(items, recipe(space, lot, self.catalog))
            by_id = {it["id"]: it for it in items}
            if in_cd:
                if space["hasOpenFrontCounter"]:
                    self.assertIn("Counter", by_id, space["id"])
                boxes = {it["id"]: world_aabb(dict(it, locationCm=it["offsetCm"])) for it in items}
                keys = list(by_id)
                for i, k1 in enumerate(keys):
                    for k2 in keys[i + 1:]:
                        if by_id[k1]["supportId"] == k2 or by_id[k2]["supportId"] == k1:
                            continue
                        self.assertFalse(boxes_overlap(boxes[k1], boxes[k2], tol=0.5), (space["id"], k1, k2))
                for it in items:
                    if it["supportId"] != "Ground":
                        support = by_id[it["supportId"]]
                        self.assert_supported(dict(it, locationCm=it["offsetCm"]),
                                              dict(support, locationCm=support["offsetCm"]))
            if bid == "BLD_D5_112":
                self.assertTrue(space["hasOpenFrontCounter"])
                self.assertTrue(any(self.plan.floor_fixture(
                    space, f"SM_Light_InteriorLamp_{i:02}", None, items) for i in range(1, 7)))
                self.assertTrue({"Counter", "Kettle", "Shelves", "Return", "Tasting",
                                 "WorkBench", "TradeLamp", "Persimmon"} <= by_id.keys())
                for parent in ("Counter", "Return", "Tasting", "WorkBench"):
                    self.assertGreaterEqual(sum(it["supportId"] == parent for it in items), 3)
            elif bid in target and (bid <= "BLD_D5_062" or bid >= "BLD_D5_084"):
                self.assertTrue({"LastSip", "Keepsake", "Unfinished"} & by_id.keys(), space["id"])
        self.assertEqual(covered, target)

    def test_review_views(self):
        cameras = d5.collect_cycles_cameras()
        self.assertEqual(cameras["D5_C4_SubZone_B"]["locationCm"], (18100, 300, 2320))
        required = {"D5_C4_SubZone_B", "C5_ScholarWell_Detail", "CrestTea_Threshold", "Orchard",
                    "CrestCart_Dusk", "CrestTea_Night", "D5C_TeaCanopy_008", "D5D_CrestTea_Exterior",
                    "D5D_OrchardShrine", "D5D_CrestOffering"}
        self.assertTrue(required <= cameras.keys())
        folder = ROOT / "Saved/Previews/ARCH-017"
        log = folder / "critique_log.json"
        if log.is_file():
            evidence = json.loads(log.read_text(encoding="utf-8-sig"))
            self.assertGreaterEqual(len(evidence.get("rounds", [])), 4)
            verdicts = evidence["verdicts"]
            self.assertTrue(required <= verdicts.keys())
            self.assertGreaterEqual(len(verdicts), 4)
            for name, verdict in verdicts.items():
                self.assertEqual(verdict, "PASS", name)
                self.assertGreater((folder / f"{name}.png").stat().st_size, 10000)


if __name__ == "__main__":
    unittest.main()
