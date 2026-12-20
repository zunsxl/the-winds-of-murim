"""T-TOOL-32. Resolve the west walk against the shipped D6 street and kit FBXs."""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), *(str(ROOT / "tools" / d) for d in ("dcc", "art", "city", "ue_import"))]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as placement
import regions.shuangjin as hooks
from regions.shuangjin import d6
from regions.shuangjin.d6 import subzone_b as west
import shuangjin_common as sj
from lint_art import arrangement_signature, inspect_fbx_extended, validate_fbx_slot_uvs
from test_shuangjin_d2_foundation import ray_top_z
from test_shuangjin_east_foundation import profile, touches
from test_shuangjin_floors import triangles


def resolve_walk(layout, catalog, heights):
    """Reserve in publication order. Keep neighboring D6 pitches in the fit."""
    specs = hooks.collect_stall_and_scene_specs(layout, heights)
    tables = [{r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives")]
    context = catalog, *tables, layout["DistrictById"], heights, specs
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space)
            for seed in layout["Stalls"] + layout["Scenes"] if "_D6_" in seed["id"]]
    overridden = (
        specs["stalls"].keys() | specs["scenes"].keys()
        | {f"{k}_Stock" for k in specs["stalls"].keys() | specs["scenes"].keys()}
    )
    scenes.back_stock(rows, tables[1], space, catalog, heights, specs, specs["ground_bearings"], overridden)
    return {r["id"]: r for r in rows}


def dress_walk(layout, catalog, rows):
    plan = placement.Plan(layout, catalog)
    plan.infrastructure()
    for row in rows.values():
        for obj in row["items"] + row.get("backStock", []):
            stock = "locationCm" in obj
            plan.add(6, obj["id"], row["id"], obj["variant"],
                     obj["locationCm"] if stock else row["centerCm"],
                     row["workYawDeg"] if stock else row["yawDeg"],
                     obj.get("offsetCm", (0, 0, 0)), obj["yawDeg"], obj["supportId"], obj["layer"])
    d6.apply_site_items(plan)
    return plan


def aabb_cm(obj, catalog):
    w, d, h = catalog[obj["variant"]]["spanCm"]
    yaw = np.deg2rad(obj["yawDeg"])
    c, s = abs(np.cos(yaw)), abs(np.sin(yaw))
    hw, hd = (w * c + d * s) / 2, (w * s + d * c) / 2
    x, y, z = obj["locationCm"]
    z0 = z - h if catalog[obj["variant"]].get("pivot") == "Suspension" else z
    return (x - hw, y - hd, z0, x + hw, y + hd, z0 + h)


def door_sweeps(layout, lot):
    boxes = []
    for door in layout["Doors"]:
        if door["buildingId"] != lot["id"]:
            continue
        x, y, z = sj.local_cm(door["locationCm"], lot["centerCm"], lot["yawDeg"])
        rule = layout["DoorsIndex"]["variants"][door["variant"]]
        half = rule["clearWidthCm"] / 2
        reach = half * 2 if door["variant"] == "SingleHinged" else half
        slide = rule["slideDistanceCm"]
        w = half + slide + 7 if slide else half + reach * 0.27 + 46
        d = 52 if slide else reach + 46
        boxes.append((x - w, y - d, z, x + w, y + d, z + 320))
    return boxes


class WestWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.specs = west.build_stall_and_scene_specs(cls.layout, cls.heights)
        cls.rows = resolve_walk(cls.layout, cls.catalog, cls.heights)
        cls.keys = cls.specs["stalls"].keys() | cls.specs["scenes"].keys()
        cls.plan = dress_walk(cls.layout, cls.catalog, cls.rows)

    @classmethod
    @lru_cache(None)
    def mesh(cls, name):
        path = cls.catalog[name]["mesh"]
        mesh = inspect_fbx_extended(ROOT / path)
        if name != "SM_Street_D6_Connections":
            errors = validate_fbx_slot_uvs(mesh, path)
            if errors:
                raise AssertionError(errors)
        return mesh

    def test_scope_and_repeatability(self):
        self.assertFalse(west.build_meshes({}))
        self.assertFalse(west.OWNED_CONNECTIVES or west.OWNED_LANDMARKS)
        self.assertEqual(set(self.specs["stalls"]), {"STL_D6_015", "STL_D6_016"})
        self.assertEqual(set(self.specs["scenes"]),
                         {f"SCN_D6_{i:02}" for i in (2, 6, 7, 15, 16, 17)})
        self.assertFalse(self.keys & d6.PROTECTED_D6_IDS)
        self.assertTrue(set(west.build_room_specs(self.layout)).issubset(d6.collect_room_specs(self.layout)))
        self.assertTrue(set(west.get_cycles_cameras()).issubset(d6.collect_cycles_cameras()))
        sigs = [arrangement_signature(self.rows[k]["items"], self.catalog)
                for k in self.rows if k.startswith("SCN_D6_")]
        self.assertEqual(len(sigs), len(set(sigs)), "Duplicate D6 scene arrangement signature")
        repeat = resolve_walk(self.layout, self.catalog, self.heights)
        self.assertEqual(self.rows, repeat)
        self.assertEqual(self.plan.rows, dress_walk(self.layout, self.catalog, repeat).rows)

    def test_tasks_and_supports(self):
        for number, task in ((2, "Kiln"), (6, "BeaconOil"), (7, "PilgrimTea"),
                             (15, "Cedar"), (16, "Sandalwood"), (17, "FogBell")):
            row = self.rows[f"SCN_D6_{number:02}"]
            self.assertIn(task, row["task"])
            self.assertGreaterEqual(sum(o["layer"] == "Incidental" for o in row["items"]), 4)
            for obj in row["items"]:
                self.assertNotRegex(obj["variant"], "Freight|Fishing")
        self.assertIn("steamSourceCm", self.rows["STL_D6_015"])
        self.assertNotIn("steamSourceCm", self.rows["STL_D6_016"])
        self.assertEqual(self.plan.rows["WestWax_Candle"]["variant"], "SM_Int_Decor_45")
        for frame in ("SCN_D6_15_Item_0", "SCN_D6_07_Item_2"):
            self.assertIn("M12", self.plan.rows[frame]["motionIds"])
            self.assertEqual(self.plan.rows[frame]["sourceId"], frame)
        self.assertIn("M04", self.plan.rows["WestPine_Lantern"]["motionIds"])
        for key in ("WestBell_Lantern", "WestOil_Lantern", "WestPine_Lantern"):
            self.assertFalse(self.plan.rows[key]["shelteredInterior"])

    def test_room_layers_clearance_and_soffits(self):
        lots = {r["id"]: r for r in self.layout["Lots"]}
        overrides = west.build_room_specs(self.layout)
        expected = {f"BLD_D6_{n:03}" for n in (1, 4, 5, 6, 20, 21, 22)}
        spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in expected]
        self.assertEqual(set(overrides), {s["id"] for s in spaces})
        self.assertEqual(len(spaces), 13)
        for space in spaces:
            key = space["id"]
            lot = lots[space["buildingId"]]
            with self.subTest(room=key):
                app = rooms.issue(None, space, lot, ({}, set()), self.catalog, overrides)
                items = app["furniture"]
                rooms.validate(items, space, self.catalog, lot)
                self.assertEqual(items, overrides[key](space, lot, self.catalog))
                ids = {i["id"]: i for i in items}
                if space["hasOpenFrontCounter"]:
                    self.assertTrue(app["hasOpenFrontCounter"])
                    self.assertEqual(ids["Counter"]["variant"], rooms.model("F29"))
                    self.assertEqual(ids["Shelves"]["variant"], rooms.model("F16"))
                    self.assertEqual(ids["Kettle"]["supportId"], "Counter")
                    self.assertTrue({"Stool0", "F1"} & ids.keys())
                    self.assertTrue(rooms.lamp_bears_on_soffit(
                        self.mesh(lot["design"]), ids["TradeLamp"]["offsetCm"]))
                self.assertGreaterEqual(len(items), 10)
                self.check_room_contacts(space, lot, ids)
                if not space["floor"]:
                    door = next((d for d in self.layout["Doors"] if d["buildingId"] == lot["id"]
                                 and d["doorId"].endswith("_Door_01")), None)
                    hearth = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                    family = "HearthEmbers" if hearth else "InteriorLamp"
                    self.assertTrue(any(self.plan.floor_fixture(
                        space, f"SM_Light_{family}_{n:02}", door, items)
                        for n in range(1, 5 if hearth else 7)))

    def check_room_contacts(self, space, lot, items):
        shell = self.mesh(lot["design"])
        hulls = np.array([v for v, _ in shell.collision_hulls.values()]) * 100
        lo, hi = hulls.min(axis=1), hulls.max(axis=1)
        sweeps = door_sweeps(self.layout, lot)
        for obj in items.values():
            box = np.array(rooms.envelope(obj, self.catalog)) + np.tile(space["anchorCm"], 2)
            hits = ((box[:3] < hi - .001) & (box[3:] > lo + .001)).all(axis=1)
            self.assertFalse(hits.any(), obj["id"])
            self.assertFalse(any(rooms.overlaps(box, sweep) for sweep in sweeps), obj["id"])
            if obj["id"] == "TradeLamp":
                continue
            parent = items.get(obj["supportId"])
            if parent:
                bearing = profile(next(triangles(self.mesh(parent["variant"])))[1])
            for x in box[[0, 3]]:
                for y in box[[1, 4]]:
                    if parent:
                        local = np.array([x, y, box[2]]) - space["anchorCm"]
                        u, v, z = sj.local_cm(local, parent["offsetCm"], parent["yawDeg"])
                        top = ray_top_z(*bearing, u, v)
                        self.assertIsNotNone(top, obj["id"])
                        self.assertAlmostEqual(top, z, delta=1)
                    else:
                        inside = ((lo[:, :2] <= (x, y)) & ((x, y) <= hi[:, :2])).all(axis=1)
                        self.assertTrue((inside & (abs(hi[:, 2] - box[2]) <= 1)).any(), obj["id"])

    def test_reloaded_street_and_display_contact(self):
        street = self.mesh("SM_Street_D6_Connections")
        self.assertLessEqual(len(street.render_polys), 280000)
        street_profile = profile(next(triangles(street))[1])
        placed = {}
        for obj in self.plan.districts[6]:
            if obj["ownerId"] not in self.keys:
                continue
            key, name = obj["id"], obj["variant"]
            mesh = self.mesh(name)
            self.assertGreaterEqual(mesh.version, 7400)
            self.assertAlmostEqual(mesh.unit_scale_factor, 1)
            self.assertEqual(len(mesh.render_polys) * 3, len(mesh.uv0_per_corner))
            self.assertLessEqual(len(mesh.material_names), 2 if name.startswith("SM_Trace") else 4)
            faces = next(triangles(mesh))[1]
            yaw = np.deg2rad(obj["yawDeg"])
            c, s = np.cos(yaw), np.sin(yaw)
            faces = faces @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + obj["locationCm"]
            placed[key] = faces
            x, y, z = obj["locationCm"]
            parent = obj["supportId"]
            with self.subTest(item=key):
                for other, other_faces in placed.items():
                    if other not in (key, parent):
                        self.assertFalse(touches(faces, other_faces), other)
                if self.catalog[name]["pivot"] == "Suspension":
                    self.assertTrue(rooms.lamp_bears_on_soffit(
                        self.mesh(self.plan.rows[parent]["variant"]), obj["offsetCm"]))
                    self.assertFalse(touches(faces - [0, 0, .01], placed[parent]))
                    self.assertAlmostEqual(faces[:, :, 2].max(), z, delta=1)
                    continue
                if parent == "Ground":
                    top = ray_top_z(*street_profile, x, y)
                    if top is None:
                        top = scenes.grade(self.heights, x, y)
                else:
                    top = ray_top_z(*profile(placed[parent]), x, y, z + 1)
                    self.assertFalse(touches(faces + [0, 0, .01], placed[parent]), parent)
                self.assertIsNotNone(top)
                self.assertAlmostEqual(faces[:, :, 2].min(), top, delta=1)
        self.assertGreater(len(placed), 50)
        self.check_building_clearance(placed)

    def check_building_clearance(self, placed):
        bounds = {k: (f.reshape(-1, 3).min(axis=0), f.reshape(-1, 3).max(axis=0)) for k, f in placed.items()}
        for lot in self.layout["Lots"]:
            if lot["districtId"] != 6 or lot["design"].startswith("SM_Landmark_"):
                continue
            shell = next(triangles(self.mesh(lot["design"])))[1]
            yaw = np.deg2rad(lot["yawDeg"])
            c, s = np.cos(yaw), np.sin(yaw)
            shell = shell @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + lot["centerCm"]
            slo, shi = shell.reshape(-1, 3).min(axis=0), shell.reshape(-1, 3).max(axis=0)
            for key, (lo, hi) in bounds.items():
                if (lo < shi).all() and (hi > slo).all():
                    self.assertFalse(touches(placed[key], shell), (key, lot["id"]))

    def test_fitted_walk_and_camera(self):
        for key in self.keys:
            r = self.rows[key]
            self.assertGreaterEqual(r["walkLaneClearCm"], 200)
            self.assertEqual(r["viewCm"][2] - r["workAnchorCm"][2], 170)
            for a, b in combinations(r["items"], 2):
                if a["offsetCm"][2] == b["offsetCm"][2]:
                    self.assertFalse(scenes.overlaps(self.rect(a), self.rect(b)), (a["id"], b["id"]))
            for item in self.plan.districts[6]:
                if item["ownerId"] != key:
                    continue
                w, d, h = self.catalog[item["variant"]]["spanCm"]
                _, y, z = sj.local_cm(item["locationCm"], r["workAnchorCm"], r["workYawDeg"])
                if self.catalog[item["variant"]]["pivot"] == "Suspension":
                    z -= h
                if z >= 192:
                    continue
                turn = np.deg2rad(item["yawDeg"] - r["workYawDeg"])
                front = y - (w * abs(np.sin(turn)) + d * abs(np.cos(turn))) / 2
                self.assertGreaterEqual(front, -r["apronCm"][1], item["id"])
                # The eye rail and the 192 cm tall walker share the aisle axis.
                distance = front + r["apronCm"][1] + r["walkLaneClearCm"] / 2
                self.assertGreaterEqual(distance, 42 + 28, item["id"])

    def rect(self, obj):
        w, d, _ = self.catalog[obj["variant"]]["spanCm"]
        return scenes.box(obj["offsetCm"], w, d, obj["yawDeg"])

    def test_shared_connectives(self):
        parts = {r["id"]: r for r in self.layout["Connectives"]}
        west_boxes = [(o["id"], aabb_cm(o, self.catalog))
                      for o in self.plan.districts[6] if o["ownerId"] in self.keys]
        for i, name, span in ((122, "SM_Conn_MasonryRetain_12", [960, 140, 385]),
                              (123, "SM_Conn_MarketArcade_11", [840, 520, 595])):
            cid = f"CONN_D6_{i}"
            part = parts[cid]
            self.assertEqual(part["design"], name)
            self.assertEqual(part["linkId"], "LNK_D6_WestSeaCliffLookout")
            self.assertEqual(self.catalog[name]["spanCm"], span)
            cbox = aabb_cm(self.plan.rows[cid], self.catalog)
            for oid, wbox in west_boxes:
                self.assertFalse(rooms.overlaps(wbox, cbox), (oid, cid))
            # The two read-only meshes arrive from parallel Wave 2 tickets.
            if (ROOT / self.catalog[name]["mesh"]).is_file():
                mesh = self.mesh(name)
                vertices = np.asarray(mesh.render_verts_m) * 100
                np.testing.assert_allclose(np.ptp(vertices, axis=0), span, rtol=.01)
                if i == 123:
                    x, y, z = vertices.T
                    self.assertFalse(((abs(y) < 100) & (z > 5) & (z < 360 - 0.001)).any())

    def test_critique_views(self):
        views = west.get_cycles_cameras()
        self.assertEqual(views["D6_C1_OverviewNW"]["locationCm"], (-8538.5, 10882.5, 8896.9))
        self.assertEqual(views["D6_C1_OverviewNW"]["targetCm"], (1901.5, 21322.5, 2571.8))
        street = profile(next(triangles(self.mesh("SM_Street_D6_Connections")))[1])
        for name in ("Lookout", "Reverse", "Kiln", "Threshold", "Wick", "Wax"):
            view = views["D6_B_" + name]
            distance = np.linalg.norm(np.subtract(view["locationCm"], view["targetCm"]))
            self.assertTrue(200 <= distance <= 600, name)
            x, y, eye = view["locationCm"]
            grade = max(scenes.grade(self.heights, x, y), ray_top_z(*street, x, y) or 0)
            self.assertTrue(160 <= eye - grade <= 200, name)

    def test_cycles_evidence(self):
        # The ticket's review plates stay local. Integrated builds have no Saved tree.
        preview = ROOT / "Saved/Previews/ARCH-019"
        if not preview.is_dir():
            self.skipTest("Cycles evidence is local to ARCH-019")
        review = (preview / "critique_log.md").read_text(encoding="utf-8")
        for n, label in enumerate(("morning", "reverse", "1830", "2300"), 1):
            plates = list(preview.glob(f"{n}_{label}_D6_*.png"))
            self.assertGreaterEqual(len(plates), 2)
            self.assertIn(f"## Cycle {n}", review)
            for path in plates:
                with Image.open(path) as im:
                    self.assertGreaterEqual(min(im.size), 1024)
                    self.assertGreater(np.std(np.asarray(im.convert("L"))), 1, path.name)


if __name__ == "__main__":
    unittest.main()
